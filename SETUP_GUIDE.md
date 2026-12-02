# 🚀 Complete Project Setup & Execution Guide (For Beginners)

> **Starting Point:** You only have **VS Code** installed on your laptop.  
> Follow this guide step-by-step to get the entire project running: **Backend API + Next.js Web Portal + Flutter Mobile App**.

---

## 📋 Phase 0: Installations (One-Time Setup)

You need to download and install **4 free tools**. 

### 1. Git (For cloning code)
* **Download:** [https://git-scm.com/downloads](https://git-scm.com/downloads)
* Run the installer and click **Next > Next > Install** with default settings.

### 2. Python (v3.11 or v3.12)
* **Download:** [https://www.python.org/downloads/](https://www.python.org/downloads/)
* ⚠️ **CRITICAL STEP DURING INSTALLATION:**  
  On the very first screen of the installer, **CHECK THE BOX** that says:  
  **`☑ Add python.exe to PATH`**  
  *(If you forget this checkbox, `python` commands will not work in terminal).*
* Click **Install Now**.

### 3. Node.js (LTS Version 20 or 22)
* **Download:** [https://nodejs.org/](https://nodejs.org/) (Download the **LTS** version).
* Run installer and keep clicking **Next > Install**. (This installs `node` and `npm`).

### 4. Flutter SDK (For Mobile App)
* **Download:** [https://docs.flutter.dev/get-started/install/windows/mobile](https://docs.flutter.dev/get-started/install/windows/mobile)
* Extract the zip file to `C:\src\flutter` (do **not** install in `C:\Program Files`).
* **Add Flutter to your Windows PATH:**
  1. Press `Windows Key` and search for **"Environment Variables"** -> Click **Edit the system environment variables**.
  2. Click **Environment Variables...** button.
  3. Under **User variables**, select `Path` and click **Edit**.
  4. Click **New** and paste: `C:\src\flutter\bin`
  5. Click **OK** on all windows.

---

## 🧩 Phase 1: VS Code Extensions

Open VS Code, press `Ctrl + Shift + X` (Extensions icon on the left sidebar), and search & install:
1. **Python** (by Microsoft)
2. **Flutter** (by Dart Code) — *this also automatically installs Dart*
3. **Tailwind CSS IntelliSense** (by Tailwind Labs)

---

## 📂 Phase 2: Clone the Project & Create Environment File

### 1. Open Terminal in VS Code
Press `Ctrl + ~` (or go to menu: **Terminal > New Terminal**).

### 2. Clone the Repository
Run:
```bash
git clone https://github.com/sumit21012006/Ganpati_Bappa_Morya.git
```
Then open the folder in VS Code:
Go to **File > Open Folder...** and select the cloned `Ganpati_Bappa_Morya` folder.

### 3. Create the `.env` file
Because secret API keys are not on GitHub, you must create the `.env` file manually:
1. In the VS Code file explorer (left side), right-click and choose **New File**.
2. Name the file exactly: `.env`
3. Paste the following contents into it and save (`Ctrl + S`):

```env
# Server Configuration
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000

# Neural Statutory Parser (Groq LLaMA-3.3-70B)
GROQ_API_KEY=your_groq_api_key_here

# Database (PostgreSQL with automatic SQLite fallback)
DATABASE_URL=sqlite:///./legal_metrology.db

# Graph Database (Multi-Hop Supply Chain)
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password

# Razorpay Test Mode
RAZORPAY_KEY_ID=your_razorpay_key_id
RAZORPAY_KEY_SECRET=your_razorpay_key_secret
RAZORPAY_WEBHOOK_SECRET=your_webhook_secret

# DocuSign Integration
DOCUSIGN_ACCOUNT_ID=your_docusign_account_id
DOCUSIGN_INTEGRATION_KEY=your_integration_key
DOCUSIGN_USER_ID=your_user_id
DOCUSIGN_PRIVATE_KEY_PATH=docusign_private.key
DOCUSIGN_SIGNER_EMAIL=your_email@example.com
```

> **Note on Database:** You **do NOT need to install PostgreSQL or Neo4j**! The backend automatically falls back to SQLite (`legal_metrology.db`) and the built-in graph projection engine included in the repo!

---

## 🏃 Phase 3: How to Run (3 Terminals in VS Code)

You will run **Backend**, **Web Portal**, and **Mobile App** in 3 separate terminals inside VS Code.

```
+-------------------------------------------------------------+
| VS CODE                                                     |
|  [ Terminal 1: Backend ]    FastAPI on http://localhost:8000|
|  [ Terminal 2: Web ]        Next.js on http://localhost:3000|
|  [ Terminal 3: Mobile ]     Flutter app (Phone/Chrome/PC)   |
+-------------------------------------------------------------+
```

---

### Terminal 1: Run the Backend (Python / FastAPI)

1. Open a new terminal in VS Code (`Ctrl + ~`).
2. Make sure you are in the project root directory.
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Start the backend server:
   ```bash
   python -m uvicorn backend.server:app --host 0.0.0.0 --port 8000 --reload
   ```
5. **Verify it works:**  
   Open your browser to: [http://localhost:8000/docs](http://localhost:8000/docs)  
   You should see the interactive FastAPI Swagger documentation.

---

### Terminal 2: Run the Web Dashboard (Next.js)

1. Click the **`+`** icon at the top right of the terminal panel to open a **second terminal**.
2. Navigate into `sih-web`:
   ```bash
   cd sih-web
   ```
3. Install Node packages (takes ~1 minute):
   ```bash
   npm install
   ```
4. Start the web portal:
   ```bash
   npm run dev
   ```
5. **Verify it works:**  
   Open your browser to: [http://localhost:3000](http://localhost:3000)  
   You will see the Maap-Tol Setu Government Portal!

---

### Terminal 3: Run the Mobile App (Flutter)

Click the **`+`** icon in terminal to open a **third terminal**.

```bash
cd mobile_app
flutter pub get
```

Now choose **one** of the 3 options below to run the app:

#### Option A: Running on a Real Android Phone via USB (Best)
1. On your Android phone, go to **Settings > About Phone** -> Tap **Build Number 7 times** to enable Developer Options.
2. In **Developer Options**, turn **ON** `USB Debugging`.
3. Connect your phone to laptop via USB cable and tap **Allow** on the phone popup.
4. In VS Code Terminal 3, run:
   ```bash
   adb reverse tcp:8000 tcp:8000
   flutter run
   ```

#### Option B: Running on Chrome Browser (No Phone Needed!)
If you don't have an Android phone or USB cable handy, you can test directly in Chrome:
```bash
flutter run -d chrome
```

#### Option C: Running as a Windows Desktop App
```bash
flutter run -d windows
```

---

## 🔑 Demo Login Credentials

You can log in to test different roles on the Web Portal (`http://localhost:3000`) and the Mobile App:

| Role | Email / Username | Password | Purpose |
| :--- | :--- | :--- | :--- |
| **Controller** | `controller@mahalm.gov.in` | `password123` | Master Controller Dashboard, Neo4j Graph, Surprise Raids, Compounding |
| **Field Inspector** | `sumit@gov.in` | `password123` | Mobile wizard, ₹10 Coin Font Calibration, Step 6 Supplier declaration |
| **Field Inspector 2** | `mihir@gov.in` | `password123` | Secondary Zonal Inspector |
| **Business Owner** | `ramesh.kirana@gmail.com` | `password123` | Retailer notice review, compounding settlement & payment |
| **Citizen** | `sumit.patil@gmail.com` | `password123` | Citizen violation reporting, bounty claims |

---

## ❓ Troubleshooting FAQ

### 1. `python` or `pip` is not recognized
* Re-run the Python installer, choose **Modify**, and check **`Add Python to environment variables (PATH)`**.
* Restart VS Code completely.

### 2. `npm` is not recognized
* Install Node.js from [nodejs.org](https://nodejs.org/) and restart VS Code.

### 3. `flutter` is not recognized
* Make sure `C:\src\flutter\bin` is added to your Windows user Environment Variables `Path`.
* Close and re-open VS Code.

### 4. Port 8000 or 3000 is already in use
* If port 8000 is busy:
  ```powershell
  Get-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess | Stop-Process -Force
  ```
* If port 3000 is busy:
  ```powershell
  Get-Process -Id (Get-NetTCPConnection -LocalPort 3000).OwningProcess | Stop-Process -Force
  ```
