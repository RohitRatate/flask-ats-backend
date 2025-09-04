"# flask-ats-backend" 
# 📄 ATS Score Checker

ATS Score Checker is an online tool that evaluates how well a resume matches the criteria used by Applicant Tracking Systems (ATS).  
ATS helps employers automate the resume screening process by filtering resumes based on their relevance to the job description and other key factors.

---

## 🚀 Features
- **Resume Upload**: Supports PDF and text resumes.  
- **Job Title & Description**: (Optional) Enter a target job title and paste a job description.  
- **NLP Parsing**: Extracts sections, skills, and keywords from resumes.  
- **ATS Scoring**: Compares extracted data with ATS rules and the provided JD.  
- **Insights & Suggestions**: Displays ATS score, section-wise reports, and improvement tips.  

---

## 📊 Workflow
1. Upload Resume  
2. (Optional) Enter Target Job Title & Paste Job Description  
3. NLP Parsing – Extract sections and keywords  
4. Scoring – Compare data against ATS rules and JD  
5. Results – ATS score + recommendations  

---

## 📑 Suggested Models

### Free Tier
| Model Name     | RPM | RPD | TPM  | TPD   | ASH | ASD |
|----------------|-----|-----|------|-------|-----|-----|
| qwen/qwen3-32b | 60  | 1K  | 6K   | 500K  | -   | -   |

### Developer Tier
| Model Name     | RPM | RPD   | TPM   | TPD | ASH | ASD |
|----------------|-----|-------|-------|-----|-----|-----|
| qwen/qwen3-32b | 1K  | 500K  | 300K  | -   | -   | -   |

---

## ⚙️ Setup Instructions

### 1️⃣ Clone the Repository
``` git clone <your-repo-url> ```
``` cd <your-repo-folder> ```

### 2️⃣ Create Virtual Environment
``` python -m venv env ```

### 3️⃣ Activate Virtual Environment
Windows
``` env\Scripts\activate ```

Mac
``` source env/bin/activate ```

### 4️⃣ Install Requirements

``` pip install -r requirements.txt ```

### 5️⃣ Configure Environment Variables
Create a .env file in the root folder and add:

``` .env
 GROQ_API_KEY = 'your_api_key_here' 
```

### 6️⃣ Run the Application
``` python app.py ```

📂 Project Structure

``` 
backend/          # Flask backend code
env/              # Virtual environment (ignored in git)
.gitignore        # Git ignore rules
requirements.txt  # Python dependencies
README.md         # Documentation

```