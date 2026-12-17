# TailorBooking – Cloud-Based Tailoring Appointment and Order Management System

TailorBooking is a full-stack cloud web application built with **Python Flask**, **HTML/CSS/JavaScript**, and **Amazon Web Services (EC2, DynamoDB, IAM, SNS)**. It helps local tailoring boutiques digitize appointments, body measurements, tailor assignments, stitching progress, doorstep deliveries, and customer feedback.

---

## 1. Project Folder Structure

```text
tailorbooking/
├── app.py                        # Flask application entry point & factory
├── config.py                     # Environment config (local vs AWS mode)
├── requirements.txt              # Python dependencies
├── .env.example                  # Sample environment variables
├── README.md                     # Setup & AWS deployment guide
├── PRESENTATION_GUIDE.md         # B.Tech college presentation & viva guide
│
├── aws/
│   ├── iam_policy.json           # Least-privilege IAM policy (DynamoDB + SNS)
│   ├── tailorbooking.service     # systemd service file for Gunicorn on EC2
│   └── nginx.conf                # Nginx reverse proxy configuration
│
├── scripts/
│   ├── setup_dynamodb.py         # Creates all 6 DynamoDB tables + GSIs on AWS
│   └── seed_data.py              # Seeds sample Admin, Tailors, Customers & Orders
│
├── services/
│   ├── db.py                     # Dual backend: DynamoDB (boto3) + Local JSON
│   ├── notifications.py          # Amazon SNS publisher + local notification log
│   └── auth.py                   # Password hashing & role-based access decorators
│
├── routes/
│   ├── main.py                   # Homepage, dashboard router, order detail, /health
│   ├── auth.py                   # Login, customer registration, logout
│   ├── customer.py               # Customer booking, measurements, tracking, feedback
│   ├── tailor.py                 # Tailor order progress, measurements & delivery
│   └── admin.py                  # Admin user mgmt, tailor assignment, moderation
│
├── templates/                    # Responsive Jinja2 HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── customer_dashboard.html
│   ├── tailor_dashboard.html
│   ├── admin_dashboard.html
│   └── order_detail.html
│
├── static/
│   ├── css/style.css             # Modern responsive styling
│   └── js/main.js                # Tabs, mobile menu, 1-click demo login, validation
│
└── tests/
    └── test_app.py               # Automated pytest suite
```

---

## 2. Step-by-Step Local Installation (Run on Your Laptop)

You can run the full application locally first (`STORAGE_MODE=local`) without needing an AWS account.

### Step 1: Open Terminal in Project Folder
```bash
cd "c:\tailorbooking 1"
```

### Step 2: Create and Activate a Virtual Environment (Recommended)
**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Required Packages
```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
copy .env.example .env      # Windows
cp .env.example .env        # Linux / macOS
```
Keep `STORAGE_MODE=local` for local testing.

### Step 5: Seed Sample Data & Run the Application
```bash
python scripts/seed_data.py
python app.py
```
Open your browser and visit: **`http://127.0.0.1:5000`**

### Step 6: Run Automated Tests
```bash
pytest -v
```

---

## 3. Sample Login Credentials for Testing

On the `/login` page, you can either type these credentials or click the **1-Click Demo Fill** buttons:

| Role     | Name           | Email                        | Password       |
| -------- | -------------- | ---------------------------- | -------------- |
| Admin    | Ananya Sharma  | `admin@tailorbooking.com`    | `Admin@123`    |
| Tailor   | Rajesh Verma   | `rajesh@tailorbooking.com`   | `Tailor@123`   |
| Tailor   | Meera Nair     | `meera@tailorbooking.com`    | `Tailor@123`   |
| Customer | Arjun Mehta    | `arjun@example.com`          | `Customer@123` |
| Customer | Priya Kulkarni | `priya@example.com`          | `Customer@123` |

---

## 4. Amazon DynamoDB Database Design

When `STORAGE_MODE=aws`, `services/db.py` uses `boto3` to connect to **6 DynamoDB tables** (`PAY_PER_REQUEST` billing mode):

| Table Name                   | Partition Key    | Global Secondary Indexes (GSI)         | Purpose                                |
| ---------------------------- | ---------------- | -------------------------------------- | -------------------------------------- |
| `TailorBooking_Users`        | `user_id`        | `EmailIndex` (`email`)                 | Customers, Tailors, Admins             |
| `TailorBooking_Appointments` | `appointment_id` | `CustomerIndex` (`customer_id`)        | Slot bookings & appointment statuses   |
| `TailorBooking_Measurements` | `measurement_id` | `CustomerIndex` (`customer_id`)        | Saved chest/waist/hip/sleeve profiles  |
| `TailorBooking_Orders`       | `order_id`       | `CustomerIndex`, `TailorIndex`         | Order pipeline, price, delivery, timeline |
| `TailorBooking_Feedback`     | `feedback_id`    | `CustomerIndex` (`customer_id`)        | Star ratings, comments, admin replies  |
| `TailorBooking_Notifications`| `notification_id`| `UserIndex` (`user_id`)                | SNS notification log & message IDs     |

---

## 5. Step-by-Step AWS Cloud Deployment Guide

### Step A: Create IAM Policy and EC2 IAM Role (AWS IAM)
1. Open the **AWS IAM Console** &rarr; **Policies** &rarr; **Create policy** &rarr; choose **JSON**.
2. Paste the contents of [`aws/iam_policy.json`](aws/iam_policy.json) and name it `TailorBookingEC2Policy`.
3. Go to **Roles** &rarr; **Create role** &rarr; Select **AWS service** &rarr; **EC2**.
4. Attach `TailorBookingEC2Policy` and name the role `TailorBookingEC2Role`.
   > Why IAM Role? Your EC2 server accesses DynamoDB and SNS securely with temporary rotating credentials—no hardcoded AWS access keys in your code!

### Step B: Set Up Amazon SNS (Notifications)
1. Open **Amazon SNS Console** &rarr; **Topics** &rarr; **Create topic**.
2. Choose **Standard**, name it `TailorBookingNotifications`, and click **Create topic**.
3. Copy the **Topic ARN** (e.g. `arn:aws:sns:ap-south-1:123456789012:TailorBookingNotifications`).
4. Click **Create subscription** &rarr; Protocol: **Email** &rarr; enter your email &rarr; confirm the subscription link sent to your inbox.

### Step C: Launch Amazon EC2 Instance
1. Open **Amazon EC2 Console** &rarr; **Launch instance**.
2. Name: `TailorBooking-Server` | OS: **Ubuntu Server 22.04/24.04 LTS** | Instance type: `t2.micro` or `t3.micro` (Free Tier eligible).
3. Security Group inbound rules:
   - **SSH (22)** from Your IP
   - **HTTP (80)** from Anywhere (`0.0.0.0/0`)
4. Under **Advanced details** &rarr; **IAM instance profile**, select `TailorBookingEC2Role`.
5. Launch and connect via SSH:
   ```bash
   ssh -i your-key.pem ubuntu@<EC2-PUBLIC-IP>
   ```

### Step D: Deploy Flask App & Provision DynamoDB Tables on EC2
Run these commands on your EC2 Ubuntu instance:
```bash
sudo apt update && sudo apt install -y python3-pip python3-venv nginx git
mkdir -p /home/ubuntu/tailorbooking
# Upload or git clone your project files into /home/ubuntu/tailorbooking
cd /home/ubuntu/tailorbooking

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
nano .env
```
In `.env`, set:
```env
FLASK_SECRET_KEY=replace-with-a-long-random-secret
FLASK_DEBUG=False
STORAGE_MODE=aws
AWS_REGION=ap-south-1
DYNAMODB_TABLE_PREFIX=TailorBooking_
SNS_TOPIC_ARN=arn:aws:sns:ap-south-1:YOUR_ACCOUNT_ID:TailorBookingNotifications
```
Now create the DynamoDB tables and seed sample data:
```bash
python scripts/setup_dynamodb.py
python scripts/seed_data.py
```

### Step E: Configure Gunicorn & Nginx for Production
```bash
sudo cp aws/tailorbooking.service /etc/systemd/system/tailorbooking.service
sudo systemctl daemon-reload
sudo systemctl enable tailorbooking
sudo systemctl start tailorbooking

sudo cp aws/nginx.conf /etc/nginx/sites-available/tailorbooking
sudo ln -s /etc/nginx/sites-available/tailorbooking /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx
```
Now open `http://<EC2-PUBLIC-IP>` in your browser!

---

## 6. Expected Outputs (What Each Page Shows)

1. **Homepage (`/`)**: Hero banner explaining the cloud tailoring platform, 4 AWS service cards (`EC2`, `DynamoDB`, `SNS`, `IAM`), role overview cards, garment catalogue, and published 5-star customer reviews.
2. **Login (`/login`) & Register (`/register`)**: Clean authentication cards with 1-click demo credential buttons for Customer, Tailor, and Admin.
3. **Customer Dashboard (`/customer/dashboard`)**:
   - 4 KPI cards (Active Orders, Delivered Orders, Appointments, Measurement Profiles).
   - **Book Appointment** form automatically creates both an Appointment (`APT-xxxx`) and a linked Order (`ORD-xxxx`) and logs/sends a booking confirmation via **Amazon SNS**.
   - **Orders & Delivery** table with visual progress bar (`10%` to `100%`) and delivery schedule.
   - **Measurements** tab to save and reuse Chest/Waist/Hip/Shoulder/Sleeve/Inseam measurements.
4. **Tailor Workbench (`/tailor/dashboard`)**:
   - Lists only orders assigned to that tailor, displays linked measurements, lets the tailor advance stages (`Cutting` &rarr; `Stitching` &rarr; `Quality Check` &rarr; `Ready for Delivery` &rarr; `Delivered`), refine customer measurements, and notify the customer automatically.
5. **Admin Control Center (`/admin/dashboard`)**:
   - Displays all orders with status filter, tailor assignment dropdown + pricing + due date, appointment status updates, customer/tailor account activation toggles, add-tailor form, and feedback reply moderation.
6. **Order Detail Tracker (`/orders/<order_id>`)**:
   - 7-step visual pipeline stepper, garment & delivery summary, measurement snapshot, and chronological activity timeline.
