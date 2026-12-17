# TailorBooking – College Presentation & Viva Guide (B.Tech Edition)

Use this document to prepare your project report, PowerPoint slides, live demo, and viva answers in simple, clear English.

---

## 1. Project Title & One-Line Pitch
**Title:** TailorBooking – Cloud-Based Tailoring Appointment and Order Management System  
**Pitch:** *“TailorBooking replaces paper registers in local tailoring shops with a secure, AWS cloud-hosted web platform where customers book fittings online, tailors track stitching stages and measurements, and admins manage the entire workflow with automated notifications.”*

---

## 2. Problem Statement (Why Do We Need This?)
Traditional local tailoring shops rely on **paper notebooks and phone calls**:
- Measurements get lost or misread.
- Customers have to repeatedly call to ask, *“Is my suit ready?”*
- Shop owners struggle to track which tailor is working on which order.
- Missed appointments and delayed deliveries hurt customer trust.

**Our Solution:** A centralized cloud web application with **three dedicated portals** (Customer, Tailor, Admin) backed by **Amazon DynamoDB** and **Amazon SNS**.

---

## 3. System Architecture Diagram

```mermaid
flowchart LR
    User["Customer / Tailor / Admin Browser"] -->|HTTP/HTTPS| Nginx["Nginx Reverse Proxy (EC2)"]
    Nginx --> Gunicorn["Gunicorn WSGI Server"]
    Gunicorn --> Flask["Python Flask Application"]
    Flask -->|IAM Role Auth| DynamoDB[("Amazon DynamoDB\n6 NoSQL Tables")]
    Flask -->|IAM Role Auth| SNS["Amazon SNS\nBooking & Order Alerts"]
    SNS --> Email["Customer Email / SMS"]
```

---

## 4. Why These AWS Services? (Explain Simply in Presentation)

1. **Amazon EC2 (Hosting):**
   - A virtual Linux server in the cloud where our Python Flask backend + Gunicorn + Nginx run 24/7.
2. **Amazon DynamoDB (Database):**
   - A fast, serverless NoSQL key-value/document database. Unlike traditional SQL servers, it scales automatically without server maintenance, and stores flexible fields like garment measurements and order timelines cleanly.
3. **AWS IAM (Security):**
   - Instead of saving secret AWS passwords/keys inside our code (which is risky), we attach an **IAM Role** (`TailorBookingEC2Role`) directly to the EC2 instance with least-privilege permissions (`aws/iam_policy.json`) only for `TailorBooking_*` tables and our SNS topic.
4. **Amazon SNS (Notifications):**
   - Automatically sends confirmation and status notifications whenever a customer books an appointment, gets assigned a tailor, or has their stitching status updated.

---

## 5. Three Modules Explained Simply

### A. Customer Module
- Registers and logs in securely (passwords hashed with PBKDF2-SHA256).
- Books appointments by choosing garment type, date, time slot, fabric, and delivery preference.
- Saves body measurement profiles (chest, waist, hip, shoulder, sleeve, length, neck, inseam).
- Tracks live stitching progress (`Pending` &rarr; `Assigned` &rarr; `Cutting` &rarr; `Stitching` &rarr; `Quality Check` &rarr; `Ready for Delivery` &rarr; `Delivered`) and expected delivery dates.
- Submits 1–5 star feedback and reviews.

### B. Tailor Module
- Logs into a focused workbench showing **only orders assigned to them**.
- Views and refines customer measurements after physical trial fittings.
- Updates order stages, progress notes, and delivery status (which notifies the customer).

### C. Admin Module
- Oversees the entire business from one dashboard.
- Adds new tailor accounts and activates/deactivates customer or tailor accounts.
- Assigns incoming orders to the right tailor, sets price and due date.
- Confirms, reschedules, or cancels appointments.
- Moderates and replies to customer feedback.

---

## 6. Live Demo Script (5-Minute Presentation Flow)

1. **Show Homepage (`/`)**: Highlight the modern design, garment list, and customer reviews.
2. **Demo Customer Flow**:
   - Log in as **Arjun** (`arjun@example.com`) using the 1-click button.
   - Save a measurement profile &rarr; Book a new appointment &rarr; Show the instant **SNS Alert** in the *SNS Alerts* tab and the new order created automatically.
3. **Demo Admin Flow**:
   - Log in as **Ananya** (`admin@tailorbooking.com`).
   - Show the newly created `Pending` order &rarr; Assign it to Tailor **Rajesh** with price and delivery date.
4. **Demo Tailor Flow**:
   - Log in as **Rajesh** (`rajesh@tailorbooking.com`).
   - Open the assigned order &rarr; Change status to `Stitching` or `Ready for Delivery` &rarr; Save.
5. **Show Order Stepper (`/orders/ORD-3001`)**:
   - Open the detailed 7-stage progress bar and chronological timeline showing the audit history.

---

## 7. Top Viva Questions & Answers

**Q1. Why did you choose DynamoDB instead of MySQL?**  
**A:** DynamoDB is serverless, requires zero database administration, scales automatically with `PAY_PER_REQUEST` pricing, and natively stores nested lists like our order activity `timeline` without needing extra join tables.

**Q2. How do you ensure security between Customer, Tailor, and Admin?**  
**A:** We use Werkzeug PBKDF2 password hashing, server-side Flask sessions, and custom `@role_required(...)` decorators. Additionally, every route checks ownership (e.g., a customer can only view their own orders; a tailor can only edit orders assigned to them).

**Q3. Why are there no AWS Access Keys in your code?**  
**A:** Putting keys in source code is a security vulnerability. In production on EC2, `boto3` automatically uses the **IAM Instance Profile Role** attached to the EC2 machine.

**Q4. How does your project run locally without an AWS bill during development?**  
**A:** We implemented a clean repository abstraction (`DatabaseService` in `services/db.py`). When `STORAGE_MODE=local`, it uses a thread-safe local JSON backend; when `STORAGE_MODE=aws`, it switches seamlessly to Amazon DynamoDB and Amazon SNS with zero route code changes.

**Q5. What is a Global Secondary Index (GSI) in your DynamoDB tables?**  
**A:** Each DynamoDB table has a primary key (like `order_id`), and we added GSIs such as `CustomerIndex` (`customer_id`), `TailorIndex` (`tailor_id`), and `EmailIndex` (`email`) so we can query orders for a specific customer or tailor fast without scanning the entire table.
