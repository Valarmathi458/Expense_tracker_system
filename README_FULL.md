# Expense IQ - Expense Tracker System

## 📋 Project Overview

**Expense IQ** is a comprehensive expense tracking and financial management system that helps users monitor their income, expenses, and budgets. The application features automatic bill/receipt scanning using OCR technology, detailed financial reports, and a mobile app for on-the-go expense management.

The system provides both a **web interface** (Flask) and a **mobile application** (Flutter) with full backend API support.

---

## ✨ Key Features

### 1. **Authentication & User Management**
- User registration and login with secure password hashing (Bcrypt)
- Password reset via email with token-based verification
- User profile settings and preferences
- JWT-based API authentication for mobile apps
- Dark mode toggle
- Currency selection (INR support)

### 2. **Expense Management**
- Add, edit, view, and delete expenses
- Expense categorization (Food, Travel, Bills, Shopping, Entertainment, Health, Education, Other)
- Bill image upload and attachment
- Soft delete with restore capability
- Recurring expense support
- Date-based expense tracking
- Custom categories creation

### 3. **Income Tracking**
- Record multiple income sources
- Income categorization (Salary, Freelance, Investment, Gift, Other)
- Income history and analytics
- Custom income categories

### 4. **Budget Management**
- Set monthly category-wise budget limits
- Track spending against budgets
- Budget alerts and notifications
- Budget overview per category
- Monthly budget management

### 5. **OCR Technology (Bill & Receipt Extraction)**
- Automatic text extraction from bill/receipt images
- Supports multiple file formats:
  - Images: PNG, JPG, JPEG
  - Documents: PDF, DOCX
- Pytesseract integration with Tesseract engine
- Extracted text stored with expense records
- Automatic category detection from extracted content

### 6. **Financial Reports**
- Daily expense summary
- Weekly expense analysis
- Monthly detailed reports
- Yearly financial overview
- Category-wise breakdown
- Income vs Expense comparison

### 7. **Dashboard**
- At-a-glance financial overview
- Recent transactions display
- Budget status summary
- Month-to-date statistics
- Visual financial insights

### 8. **Mobile API**
- RESTful API endpoints for Flutter mobile app
- Full feature parity with web application
- Mobile-optimized data responses
- Base64 image upload/download support

### 9. **Notifications System**
- In-app alerts and notifications
- Budget threshold alerts
- User notification preferences

---

## 🛠️ Technology Stack

### **Backend**
| Technology | Version | Purpose |
|-----------|---------|---------|
| Python | 3.x | Programming Language |
| Flask | 3.0.0 | Web Framework |
| Flask-SQLAlchemy | 3.1.1 | ORM & Database |
| Flask-Login | 0.6.3 | Session Management |
| Flask-Bcrypt | 1.0.1 | Password Hashing |
| Flask-JWT-Extended | 4.6.0 | JWT Authentication |
| Flask-Mail | 0.9.1 | Email Support |
| SQLite | - | Database |

### **Document & Image Processing**
| Technology | Purpose |
|-----------|---------|
| Pytesseract | OCR Text Recognition |
| OpenCV (opencv-python) | Image Processing |
| NumPy | Numerical Computing |
| Pillow | Image Manipulation |
| PyMuPDF (fitz) | PDF Processing |
| pdf2image | PDF to Image Conversion |
| python-docx | DOCX File Processing |
| Tesseract Engine | OCR OCR Engine (Local) |

### **Security & Utilities**
| Technology | Purpose |
|-----------|---------|
| Cryptography | Encryption/Decryption |
| python-dotenv | Environment Variables |
| itsdangerous | Token Generation |

### **Frontend**
| Technology | Purpose |
|-----------|---------|
| HTML5 | Markup |
| CSS3 | Styling |
| JavaScript | Interactivity |
| Jinja2 Template | Server-side Rendering |

### **Mobile**
| Technology | Purpose |
|-----------|---------|
| Flutter | Mobile App Framework |
| Dart | Mobile Programming Language |
| Android SDK | Android Development |

---

## 📁 Project Structure

```
expense-main/
├── app.py                      # Flask application factory
├── _run_app_once.py           # Application entry point
├── extensions.py              # Flask extensions (db, auth, etc.)
├── models.py                  # SQLAlchemy ORM models
├── requirements.txt           # Python dependencies
├── README.md                  # Project documentation
│
├── routes/                    # Application blueprints
│   ├── __init__.py
│   ├── auth.py               # Authentication routes
│   ├── dashboard.py          # Dashboard routes
│   ├── expenses.py           # Expense CRUD routes
│   ├── income.py             # Income CRUD routes
│   ├── budgets.py            # Budget management routes
│   ├── reports.py            # Financial reports routes
│   ├── api.py                # Web API routes
│   ├── mobile_api.py         # Mobile API routes
│   └── ocr.py                # OCR/Bill extraction routes
│
├── static/                    # Static assets
│   ├── css/
│   │   └── app.css           # Application styles
│   ├── js/
│   │   └── app.js            # Frontend JavaScript
│   └── uploads/
│       └── bills/            # Bill image uploads storage
│
├── templates/                 # HTML templates
│   ├── base.html             # Base template
│   ├── dashboard.html
│   ├── auth/                 # Authentication templates
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── forgot_password.html
│   │   ├── reset_password.html
│   │   └── settings.html
│   ├── expenses/
│   │   ├── list.html
│   │   └── form.html
│   ├── income/
│   │   ├── list.html
│   │   └── form.html
│   ├── budgets/
│   │   └── list.html
│   └── reports/
│       ├── daily.html
│       ├── weekly.html
│       ├── monthly.html
│       └── yearly.html
│
├── utils/                     # Utility modules
│   ├── __init__.py
│   ├── categories.py         # Category utilities
│   ├── helpers.py            # Template helpers
│   ├── notifications.py      # Notification system
│   └── seed.py               # Database seeding
│
├── tesseract/                # OCR engine & resources
│   ├── tesseract.exe        # Tesseract executable
│   ├── tessdata/            # Language models
│   │   ├── eng.traineddata
│   │   └── osd.traineddata
│   └── doc/                 # Tesseract documentation
│
├── flutter_app/             # Flutter mobile application
│   └── mobile_app/
│       ├── lib/             # Dart source code
│       ├── android/         # Android build files
│       ├── pubspec.yaml     # Flutter dependencies
│       └── ...
│
└── instance/                # Instance folder (runtime)
    └── expenseiq.db         # SQLite database

```

---

## 🗄️ Database Schema

### **Users Table**
```
- id (Primary Key)
- username (Unique)
- email (Unique)
- password_hash
- app_password_encrypted
- dark_mode (Boolean)
- currency (String)
- created_at (DateTime)
```

### **Expenses Table**
```
- id (Primary Key)
- user_id (Foreign Key)
- title
- amount
- category
- date
- system_date
- note
- bill_image (file path)
- extracted_text (OCR output)
- is_recurring (Boolean)
- is_deleted (Boolean, Soft Delete)
- deleted_at
- created_at
- updated_at
```

### **Incomes Table**
```
- id (Primary Key)
- user_id (Foreign Key)
- title
- amount
- category
- date
- note
- is_deleted (Boolean)
- deleted_at
- created_at
- updated_at
```

### **Budgets Table**
```
- id (Primary Key)
- user_id (Foreign Key)
- category
- amount (limit)
- year
- month
- is_deleted (Boolean)
- deleted_at
- created_at
- updated_at
```

### **Notifications Table**
```
- id (Primary Key)
- user_id (Foreign Key)
- message
- type
- is_read (Boolean)
- created_at
```

### **Categories Table**
```
- id (Primary Key)
- user_id (Foreign Key)
- name
- type (income/expense)
```

### **Password Reset Tokens Table**
```
- id (Primary Key)
- user_id (Foreign Key)
- token
- expires_at (DateTime)
- created_at
```

---

## 🚀 Getting Started

### Prerequisites
- **Python 3.x** installed
- **pip** package manager
- **Virtual Environment** (recommended)
- **Git** (for version control)
- **Tesseract OCR Engine** (for bill scanning feature)

### Installation Steps

#### 1. **Clone or Extract the Repository**
```bash
cd Expense_tracker_system
```

#### 2. **Create Virtual Environment**
```bash
python -m venv .venv
```

#### 3. **Activate Virtual Environment**

**On Windows (PowerShell):**
```powershell
.\.venv\Scripts\Activate.ps1
```

**On Windows (Command Prompt):**
```cmd
.venv\Scripts\activate.bat
```

**On macOS/Linux:**
```bash
source .venv/bin/activate
```

#### 4. **Navigate to Application Directory**
```bash
cd expense-main/expense-main
```

#### 5. **Install Dependencies**
```bash
pip install -r requirements.txt
```

#### 6. **Configure Environment Variables** (Optional)
Create a `.env` file in the application directory:
```env
# Flask Configuration
SECRET_KEY=your-secret-key-change-in-production
DATABASE_URL=sqlite:///expenseiq.db

# JWT Configuration
JWT_SECRET_KEY=your-jwt-secret-key

# Email Configuration
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password
EMAIL_CREDENTIALS_KEY=your-encryption-key

# URL Configuration
BASE_URL=http://localhost:5000
APP_BASE_URL=http://localhost:5000
RESET_PASSWORD_BASE_URL=http://localhost:5000/reset-password
```

---

## ▶️ Running the Application

### **Method 1: Using the Entry Point Script (Recommended)**
```bash
python _run_app_once.py
```

### **Method 2: Using Flask Directly**
```bash
python app.py
```

### **Method 3: Using Flask CLI**
```bash
flask run
```

### **Access the Application**
The application will start on:
- **Local Access:** http://127.0.0.1:5000
- **Network Access:** http://192.168.1.24:5000 (or your machine's IP)

### **Default Account** (After First Run)
- The application auto-seeds sample data on first run
- Check the dashboard for test accounts

---

## 📱 API Endpoints

### **Authentication**
```
POST   /register                    - Register new user
POST   /login                       - User login
GET    /logout                      - User logout
POST   /forgot-password             - Request password reset
POST   /reset-password/<token>      - Reset password with token
GET/POST /settings                  - User preferences
```

### **Web API Routes** (`/api/`)
```
GET    /api/dashboard              - Dashboard data
POST   /api/expenses               - Create expense
GET    /api/expenses               - List expenses
PUT    /api/expenses/<id>          - Update expense
DELETE /api/expenses/<id>          - Delete expense

POST   /api/incomes                - Create income
GET    /api/incomes                - List incomes
PUT    /api/incomes/<id>           - Update income
DELETE /api/incomes/<id>           - Delete income

POST   /api/budgets                - Create budget
GET    /api/budgets                - List budgets
PUT    /api/budgets/<id>           - Update budget
DELETE /api/budgets/<id>           - Delete budget
```

### **Mobile API Routes**
```
POST   /mobile/login               - Mobile login
POST   /mobile/register            - Mobile registration
GET    /mobile/expenses            - Expenses list
POST   /mobile/expenses            - Create expense
GET    /mobile/incomes             - Incomes list
POST   /mobile/incomes             - Create income
GET    /mobile/budgets             - Budgets list
POST   /mobile/upload-bill         - Upload bill image
```

### **OCR Routes**
```
POST   /ocr/extract                - Extract text from bill/receipt
POST   /ocr/upload-bill            - Upload and process bill image
```

### **Reports Routes**
```
GET    /reports/daily              - Daily report
GET    /reports/weekly             - Weekly report
GET    /reports/monthly            - Monthly report
GET    /reports/yearly             - Yearly report
```

---

## 🔐 Security Features

✅ **Password Security**
- Bcrypt hashing for password storage
- Secure password reset tokens
- Token expiration

✅ **Authentication**
- Flask-Login session management
- JWT token support for APIs
- Login required decorators on protected routes

✅ **Data Protection**
- Encrypted sensitive data (app passwords)
- CSRF protection via Flask
- SQL injection prevention via SQLAlchemy ORM

✅ **Email Security**
- Secure SMTP connection (TLS/SSL)
- Token-based password reset
- Email verification support

---

## 📊 Key Modules Explained

### **app.py**
- Flask application factory pattern
- Extension initialization (db, auth, mail, jwt)
- Blueprint registration
- Database initialization and seeding
- Table migration handling

### **models.py**
- 7 core SQLAlchemy models: User, Expense, Income, Budget, Category, Notification, PasswordResetToken
- Relationship definitions with cascade deletes
- Default categories definition
- Currency support

### **routes/auth.py**
- User registration with validation
- Login/logout functionality
- Password reset workflow
- Settings management
- Email verification

### **routes/expenses.py & routes/income.py**
- CRUD operations for expenses and incomes
- Soft delete implementation
- Category management
- Data validation

### **routes/budgets.py**
- Monthly budget creation and management
- Budget vs actual spending comparison
- Budget alerts

### **routes/dashboard.py**
- Aggregated financial data
- Summary statistics
- Recent transactions

### **routes/reports.py**
- Daily, weekly, monthly, yearly reports
- Category analysis
- Income vs expense charts
- Export capabilities

### **routes/ocr.py**
- Image and document processing
- Tesseract OCR integration
- Multi-format support (PNG, JPG, PDF, DOCX)
- Automatic text extraction

### **utils/seed.py**
- Database initialization
- Sample data creation
- Default categories setup

---

## 🚀 Mobile Application (Flutter)

The **Flutter mobile app** (`flutter_app/mobile_app/`) provides full expense tracking on Android devices.

### **Building the Mobile App**

#### Prerequisites:
- Flutter SDK installed
- Android SDK configured
- Gradle configured

#### Build Commands:
```bash
# Navigate to mobile app directory
cd flutter_app/mobile_app

# Get dependencies
flutter pub get

# Build APK
flutter build apk

# Run on connected device/emulator
flutter run
```

#### Features:
- Full expense and income management
- Real-time synchronization with backend
- OCR bill upload
- Budget tracking
- Offline support (cached data)
- Push notifications

---

## 📝 Configuration Guide

### **Database**
- Default: SQLite (`expenseiq.db`)
- For production, modify `DATABASE_URL` in `.env`

### **File Uploads**
- Bills are stored in `static/uploads/bills/`
- Maximum file size: Configurable in Flask settings

### **Email**
- Default: Console output (non-functional)
- Configure `MAIL_*` variables for actual email sending
- Gmail requires "App Passwords" (not regular password)

### **OCR**
- Tesseract engine included locally in `tesseract/` directory
- Supports English language by default
- Additional language models can be added to `tessdata/`

### **JWT**
- No token expiration by default
- Configure `JWT_ACCESS_TOKEN_EXPIRES` for token TTL

---

## 🐛 Troubleshooting

### **Import Errors**
- Ensure all requirements from `requirements.txt` are installed
- Virtual environment should be activated

### **Database Errors**
- Delete `expenseiq.db` to reset database
- Run `python app.py` to recreate with fresh schema

### **OCR Not Working**
- Verify Tesseract is installed
- Check `tesseract/tesseract.exe` exists
- Install required image libraries: `pip install opencv-python pytesseract`

### **Port Already in Use**
- Change port in `_run_app_once.py`: `app.run(port=5001)`
- Or kill the process using port 5000

### **Email Issues**
- Verify SMTP credentials
- Enable "Less secure app access" (Gmail) or use "App Password"
- Check firewall rules for SMTP port access

---

## 📚 Dependencies Summary

**Web Framework & Database:**
- Flask, Flask-SQLAlchemy, Flask-Login, Flask-Bcrypt, Flask-JWT-Extended, Flask-Mail

**Image & Document Processing:**
- Pillow, OpenCV, pytesseract, PyMuPDF, pdf2image, python-docx

**Utilities:**
- python-dotenv, cryptography, itsdangerous, NumPy

**Total Packages:** 16 core dependencies

---

## 🌟 Development & Contribution

### **Code Structure**
- Models in `models.py`
- Routes organized in separate blueprint files
- Utilities in `utils/` folder
- Templates follow structure mirroring routes

### **Adding New Features**
1. Create model in `models.py`
2. Create blueprint in `routes/`
3. Add templates in `templates/`
4. Register blueprint in `app.py`
5. Add API endpoints in `routes/api.py` or `routes/mobile_api.py`

### **Database Migrations**
- Schema changes handled in `app.py` startup
- Ensure backward compatibility with existing data

---

## 📄 License & Credits

This is a comprehensive expense tracking system built with modern web technologies. 
Designed for personal and small business financial management.

---

## 📞 Support & Documentation

For detailed feature documentation, refer to:
- `routes/*.py` - Route-specific documentation
- `models.py` - Database schema documentation
- `.env` example for configuration
- HTML templates for UI structure

---

## ✅ Checklist for First Run

- [ ] Python 3.x installed
- [ ] Virtual environment created and activated
- [ ] `requirements.txt` installed
- [ ] Navigate to `expense-main/expense-main` directory
- [ ] Run `python _run_app_once.py`
- [ ] Access http://127.0.0.1:5000
- [ ] Create new account or use seeded test data
- [ ] Explore dashboard and features

---

**Last Updated:** March 2026  
**Version:** 1.0.0  
**Status:** Production Ready
