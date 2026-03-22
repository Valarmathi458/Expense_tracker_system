"""
routes/ocr.py — Automatic bill/receipt extraction (OCR)
-------------------------------------------------------
Supports: PNG/JPG/JPEG, PDF, DOCX

Notes:
- Keeps existing endpoints and response keys used by the UI.
- No DB schema changes; uses existing Category table for category detection only.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

try:
    from models import Category
except ImportError:
    import sys

    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from models import Category

HAS_OCR = False
try:
    import cv2
    import numpy as np
    import pytesseract

    _BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _tesseract_guess = os.path.join(_BASE_DIR, "tesseract", "tesseract.exe")
    if os.path.exists(_tesseract_guess):
        pytesseract.pytesseract.tesseract_cmd = _tesseract_guess
    HAS_OCR = True
except ImportError:
    print("OCR Warning: pytesseract, opencv-python, or numpy not installed.")

HAS_PYMUPDF = False
try:
    import fitz  # PyMuPDF

    HAS_PYMUPDF = True
except Exception:
    fitz = None

HAS_PDF2IMAGE = False
try:
    from pdf2image import convert_from_bytes  # requires poppler installed on host

    HAS_PDF2IMAGE = True
except Exception:
    convert_from_bytes = None

try:
    import boto3  # optional AWS Textract fallback
except Exception:
    boto3 = None

ocr_bp = Blueprint("ocr", __name__, url_prefix="/api/ocr")


@ocr_bp.route("/scan-expense-bill", methods=["POST"])
@login_required
def scan_expense_bill():
    return process_receipt("expense")


@ocr_bp.route("/scan-income-bill", methods=["POST"])
@login_required
def scan_income_bill():
    return process_receipt("income")


def _cv2_from_bytes(file_bytes: bytes):
    np_arr = np.frombuffer(file_bytes, np.uint8)
    return cv2.imdecode(np_arr, cv2.IMREAD_COLOR)


def _resize_for_ocr(gray, max_w=2200):
    h, w = gray.shape[:2]
    if w <= 0 or h <= 0:
        return gray
    if w > max_w:
        scale = max_w / float(w)
        return cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    if w < 1100:
        scale = 1100 / float(w)
        return cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return gray


def _deskew(img):
    try:
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img

        bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        coords = cv2.findNonZero(bw)
        if coords is None or len(coords) < 100:
            return img

        rect = cv2.minAreaRect(coords)
        angle = rect[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle

        if abs(angle) < 0.6:
            return img

        h, w = gray.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    except Exception:
        return img


def preprocess_image(image_bgr):
    if image_bgr is None:
        return None

    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    gray = _resize_for_ocr(gray)

    # Low-light compensation
    try:
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
    except Exception:
        pass

    # Noise removal
    gray = cv2.medianBlur(gray, 3)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)

    # Sharpen (unsharp mask)
    blur = cv2.GaussianBlur(gray, (0, 0), 1.0)
    sharp = cv2.addWeighted(gray, 1.6, blur, -0.6, 0)

    # Adaptive thresholding (robust to uneven lighting)
    thr = cv2.adaptiveThreshold(
        sharp, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )

    # Deskew (tilt correction)
    thr = _deskew(thr)
    return thr


def extract_with_textract(file_bytes: bytes) -> str:
    if not boto3:
        return ""
    try:
        textract = boto3.client("textract", region_name="us-east-1")
        response = textract.detect_document_text(Document={"Bytes": file_bytes})
        text = ""
        for item in response.get("Blocks", []):
            if item.get("BlockType") == "LINE":
                text += (item.get("Text") or "") + "\n"
        return text
    except Exception as e:
        print("Textract Error:", e)
        return ""


def _pdf_to_images(pdf_bytes: bytes, max_pages=3):
    images = []
    if HAS_PYMUPDF and fitz:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_count = min(doc.page_count, max_pages)
        mat = fitz.Matrix(2.0, 2.0)
        for i in range(page_count):
            page = doc.load_page(i)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = _cv2_from_bytes(pix.tobytes("png"))
            if img is not None:
                images.append(img)
        return images

    if HAS_PDF2IMAGE and convert_from_bytes:
        try:
            pil_images = convert_from_bytes(pdf_bytes, first_page=1, last_page=max_pages)
            for pil in pil_images:
                buf = io.BytesIO()
                pil.convert("RGB").save(buf, format="PNG")
                img = _cv2_from_bytes(buf.getvalue())
                if img is not None:
                    images.append(img)
        except Exception:
            return []
    return images


def _docx_to_images_and_text(docx_bytes: bytes, max_images=5):
    images = []
    text = ""

    # Embedded images
    try:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            media = [n for n in zf.namelist() if n.startswith("word/media/")]
            for name in sorted(media)[:max_images]:
                try:
                    img = _cv2_from_bytes(zf.read(name))
                    if img is not None:
                        images.append(img)
                except Exception:
                    continue
    except Exception:
        pass

    # Digitally-generated invoices often have selectable text in docx
    try:
        from docx import Document  # python-docx

        doc = Document(io.BytesIO(docx_bytes))
        parts = []
        for p in doc.paragraphs:
            t = (p.text or "").strip()
            if t:
                parts.append(t)
        text = "\n".join(parts)
    except Exception:
        text = ""

    return images, text


def _ocr_images(images_bgr):
    if not HAS_OCR:
        return ""

    texts = []
    for img in images_bgr:
        processed = preprocess_image(img)
        if processed is None:
            continue

        cfgs = [
            "--oem 3 --psm 6 -l eng",
            "--oem 3 --psm 4 -l eng",
            "--oem 3 --psm 11 -l eng",
        ]
        best = ""
        for cfg in cfgs:
            try:
                t = pytesseract.image_to_string(processed, config=cfg) or ""
            except Exception:
                t = ""
            if len(t.strip()) > len(best.strip()):
                best = t
            if len(best.strip()) >= 60:
                break

        # Fallback: run OCR on deskewed grayscale too (some receipts fail with thresholding)
        if len(best.strip()) < 30:
            try:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                gray = _resize_for_ocr(gray)
                gray = _deskew(gray)
                t2 = pytesseract.image_to_string(gray, config="--oem 3 --psm 6 -l eng") or ""
                if len(t2.strip()) > len(best.strip()):
                    best = t2
            except Exception:
                pass

        if best.strip():
            texts.append(best.strip())

    return "\n\n".join(texts).strip()


_BILL_KEYWORDS = {
    "total",
    "amount",
    "invoice",
    "receipt",
    "gst",
    "bill",
    "tax",
    "subtotal",
    "payment",
    "paid",
    "due",
    "balance",
    "net",
    "grand total",
    "cash",
    "card",
    "upi",
    "change",
}


def _normalize_text(text: str) -> str:
    return (text or "").replace("\u00a0", " ")


def _has_bill_keywords(text_lower: str) -> bool:
    return any(kw in text_lower for kw in _BILL_KEYWORDS)


def _parse_date_candidates(text: str):
    candidates = []
    patterns = [
        (r"\b(20\d{2})[-/\.](\d{1,2})[-/\.](\d{1,2})\b", "ymd"),
        (r"\b(\d{1,2})[-/\.](\d{1,2})[-/\.](20\d{2})\b", "mdy_or_dmy"),
        (r"\b(\d{1,2})\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s*(20\d{2})\b", "dmony"),
        (r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s*(\d{1,2})[,]?\s*(20\d{2})\b", "mondy"),
    ]
    for pat, kind in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            candidates.append((kind, m.groups()))
    return candidates


def extract_date(text):
    text = _normalize_text(text or "")
    month_map = {
        "jan": 1,
        "feb": 2,
        "mar": 3,
        "apr": 4,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "aug": 8,
        "sep": 9,
        "oct": 10,
        "nov": 11,
        "dec": 12,
    }

    for kind, g in _parse_date_candidates(text):
        try:
            if kind == "ymd":
                y, m, d = int(g[0]), int(g[1]), int(g[2])
            elif kind == "mdy_or_dmy":
                a, b, y = int(g[0]), int(g[1]), int(g[2])
                # Heuristic: if first part > 12 -> D/M/Y else M/D/Y
                if a > 12 and b <= 12:
                    d, m = a, b
                else:
                    m, d = a, b
            elif kind == "dmony":
                d = int(g[0])
                m = month_map[g[1].lower()[:3]]
                y = int(g[2])
            else:  # mondy
                m = month_map[g[0].lower()[:3]]
                d = int(g[1])
                y = int(g[2])

            dt = datetime(y, m, d)
            if 2000 <= dt.year <= 2100:
                return dt.strftime("%Y-%m-%d")
        except Exception:
            continue
    return None


def _money_candidates(s: str):
    s = _normalize_text(s).replace("O", "0")
    pat = r"(?<!\d)(?:₹|rs\.?|inr|\$|usd|eur|gbp)?\s*(\d{1,3}(?:[,\s]\d{3})*(?:\.\d{1,2})|\d+(?:\.\d{1,2})?)(?!\d)"
    out = []
    for m in re.finditer(pat, s, flags=re.IGNORECASE):
        raw = m.group(1)
        if not raw:
            continue
        raw = raw.replace(" ", "").replace(",", "")
        try:
            v = float(raw)
        except Exception:
            continue
        if 0 < v < 10_000_000:
            out.append(v)
    return out


def extract_amount(text):
    text = _normalize_text(text or "")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    total_keys = [
        "grand total",
        "total due",
        "amount due",
        "balance due",
        "net payable",
        "net amount",
        "payable",
        "total",
        "amount",
    ]

    totals = []
    for ln in lines:
        ll = ln.lower()
        if any(k in ll for k in total_keys):
            totals.extend(_money_candidates(ln))
    if totals:
        return float(max(totals))

    cands = _money_candidates(text)
    if not cands:
        return None
    cands_sorted = sorted(cands)
    if len(cands_sorted) <= 2:
        return float(max(cands_sorted))
    return float(cands_sorted[int(0.85 * (len(cands_sorted) - 1))])


def extract_vendor(text):
    text = _normalize_text(text or "")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return "Unknown Vendor"

    noise = {
        "welcome",
        "receipt",
        "invoice",
        "date",
        "time",
        "tax",
        "total",
        "amount",
        "subtotal",
        "gst",
        "cashier",
        "thank",
        "thanks",
        "phone",
        "email",
    }
    for ln in lines[:8]:
        ll = ln.lower()
        if len(ln) < 3:
            continue
        if any(n in ll for n in noise):
            continue
        if sum(ch.isalpha() for ch in ln) < 2:
            continue
        if sum(ch.isdigit() for ch in ln) > max(6, len(ln) // 2):
            continue
        return ln[:60]
    return lines[0][:60]


def extract_items(text):
    items = []
    lines = (text or "").split("\n")
    for line in lines:
        match = re.search(r"(.*?)\s+(\d+(?:\.\d{2})?)$", line.strip())
        if match:
            name = match.group(1).strip()
            price = float(match.group(2))
            if (
                name
                and not any(char.isdigit() for char in name)
                and name.lower()
                not in ["total", "subtotal", "tax", "amount", "balance", "change", "cash"]
            ):
                items.append({"name": name, "price": price})
    return items


def detect_best_category(text, custom_categories=None):
    if custom_categories:
        for cat in custom_categories:
            if str(cat).lower() in text:
                return cat
    keywords = {
        "Food": ["restaurant", "cafe", "coffee", "food", "burger", "pizza"],
        "Travel": ["uber", "taxi", "hotel", "airline", "flight"],
        "Bills": ["utility", "electric", "water", "internet", "phone"],
        "Shopping": ["amazon", "walmart", "target", "mall"],
        "Salary": ["payroll", "salary", "bonus", "deposit"],
    }
    for category, words in keywords.items():
        if any(word in text for word in words):
            return category
    return "Other"


def process_receipt(expected_type: str):
    if "bill" not in request.files:
        return jsonify({"error": "No file provided."}), 400

    file = request.files["bill"]
    if not file or not (file.filename or "").strip():
        return jsonify({"error": "No selected file."}), 400

    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()

    allowed_exts = {".png", ".jpg", ".jpeg", ".pdf", ".docx", ".doc"}
    if ext not in allowed_exts:
        return jsonify({"error": "Unsupported file format. Please upload PNG, JPG, JPEG, PDF, DOC, or DOCX."}), 400

    file_bytes = file.read()
    if not file_bytes:
        return jsonify({"error": "Empty file."}), 400

    if ext == ".doc":
        return jsonify({"error": "Unsupported file format. Please upload a DOCX instead of DOC."}), 400

    try:
        images = []
        extracted_text = ""

        if ext in {".png", ".jpg", ".jpeg"}:
            img = _cv2_from_bytes(file_bytes)
            if img is None:
                return jsonify({"error": "Unsupported file format or corrupted image."}), 400
            images = [img]
            extracted_text = _ocr_images(images)

        elif ext == ".pdf":
            images = _pdf_to_images(file_bytes, max_pages=3)
            if not images:
                return jsonify({"error": "Unsupported file format or corrupted PDF."}), 400
            extracted_text = _ocr_images(images)

        elif ext == ".docx":
            images, doc_text = _docx_to_images_and_text(file_bytes, max_images=5)
            extracted_text = _ocr_images(images) if images else ""
            if len(extracted_text.strip()) < 30 and (doc_text or "").strip():
                extracted_text = (extracted_text + "\n\n" + doc_text).strip() if extracted_text.strip() else doc_text.strip()

        if (not extracted_text) or len(extracted_text.strip()) < 10:
            tex = extract_with_textract(file_bytes)
            if len(tex.strip()) > len((extracted_text or "").strip()):
                extracted_text = tex

        extracted_text = _normalize_text(extracted_text).strip()
        if not extracted_text:
            return jsonify({"error": "Unable to read text clearly."}), 400

        text_lower = extracted_text.lower()
        if not _has_bill_keywords(text_lower):
            return jsonify({"error": "This does not appear to be a bill or receipt."}), 400

        vendor = extract_vendor(extracted_text)
        amount = extract_amount(extracted_text)
        date = extract_date(extracted_text)
        items = extract_items(extracted_text)

        type_detected = expected_type
        income_kw = ["salary", "payment received", "transfer", "deposit", "credited"]
        expense_kw = ["purchase", "restaurant", "bill", "invoice", "debit"]
        if any(kw in text_lower for kw in income_kw):
            type_detected = "income"
        elif any(kw in text_lower for kw in expense_kw):
            type_detected = "expense"

        custom_cats = [c.name for c in Category.query.filter_by(user_id=current_user.id, type=type_detected).all()]
        category = detect_best_category(text_lower, custom_cats)

        return jsonify(
            {
                "vendor": vendor,
                "amount": amount,
                "date": date,
                "items": items,
                "total": amount,
                "type": type_detected,
                "category": category,
                "extracted_text": extracted_text,
            }
        )
    except Exception as e:
        print("Processing Error:", e)
        return jsonify({"error": "Server error while processing the bill."}), 500
