import os
import PyPDF2
from groq import Groq
from docx import Document
import spacy
import re
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.datastructures import FileStorage
from dotenv import load_dotenv

# --- Flask App Setup ---
app = Flask(__name__)
CORS(app) # Enable CORS for all routes during development

# --- Resume Validation ---
def is_valid_resume(resume_text):
    """
    Returns True if resume passes basic validity checks, otherwise False.
    """
    words = resume_text.split()
    word_count = len(words)

    # Minimum length check
    if word_count < 100:
        return False, "Resume seems too short. Please upload a complete resume."

    # Check for at least one common section header
    required_sections = ["experience", "education", "skills", "summary", "projects"]
    if not any(section in resume_text.lower() for section in required_sections):
        return False, "Resume missing common sections (e.g., Experience, Education, Skills)."

    # Check for contact info (email or phone)
    if not re.search(r'\b[\w\.-]+@[\w\.-]+\.\w{2,4}\b', resume_text) and not re.search(r'\b\d{10}\b', resume_text):
        return False, "Resume missing contact details (email/phone)."

    # Keyword stuffing detection
    from collections import Counter
    word_freq = Counter([w.lower() for w in words if w.isalpha()])
    most_common_word, freq = word_freq.most_common(1)[0]
    if freq / word_count > 0.2:  # If one word is >20% of the text
        return False, "Resume appears to contain excessive repetition."

    return True, ""


# --- Configuration ---
# IMPORTANT: Never hardcode API keys in a production environment.
# Use environment variables.
# export GROQ_API_KEY='your_api_key_here'
# Load environment variables from .env
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
print(GROQ_API_KEY)
client = None
if GROQ_API_KEY:
    try:
        client = Groq(api_key=GROQ_API_KEY)
        print("Groq client initialized.")
    except Exception as e:
        # A more specific error for an invalid key
        print(f"Error initializing Groq client. Check your API key: {e}")
        client = None
else:
    print("Warning: GROQ_API_KEY environment variable not set. Groq API calls will fail.")
    client = None

# Load spaCy model only once
nlp_model = None
try:
    nlp_model = spacy.load('en_core_web_sm')
    print("SpaCy model 'en_core_web_sm' loaded successfully.")
except OSError:
    print("SpaCy model 'en_core_web_sm' not found. Please run: `python -m spacy download en_core_web_sm` in your terminal.")

# --- Multi-format Document Extraction ---
def extract_text_from_file(file_object):
    """
    Extracts text from PDF or DOCX file objects (Flask FileStorage or local path).
    Refactored for clarity and better error handling.
    """
    text = ""
    file_extension = ""
    
    # Handle both FileStorage objects from Flask and local file paths
    if isinstance(file_object, FileStorage):
        filename = file_object.filename
        file_extension = os.path.splitext(filename)[1].lower()
    elif isinstance(file_object, str):
        filename = file_object
        file_extension = os.path.splitext(filename)[1].lower()
    else:
        return None # Invalid file object type

    try:
        if file_extension == ".pdf":
            reader = PyPDF2.PdfReader(file_object)
            for page in reader.pages:
                text += page.extract_text() or ""
        elif file_extension == ".docx":
            doc = Document(file_object)
            for para in doc.paragraphs:
                text += para.text + "\n"
        else:
            print(f"Unsupported file type: {file_extension}. Please use PDF or DOCX.")
            return None
    except Exception as e:
        print(f"Error reading file '{filename}': {e}")
        return None
        
    return text.strip() if text else "" # Return a clean string or empty string

# --- Structured NLP for Pre-processing ---
def perform_structured_analysis(resume_text, job_description_text, nlp_model, target_job_role=""):
    """
    Performs structured NLP analysis on the resume and job description.
    """
    if not nlp_model:
        return {"error": "SpaCy NLP model not loaded."}

    # Use a more robust tokenization for keyword matching
    jd_keywords = set(word.text.lower() for word in nlp_model(job_description_text) if not word.is_stop and word.is_alpha) if job_description_text else set()
    resume_keywords = set(word.text.lower() for word in nlp_model(resume_text) if not word.is_stop and word.is_alpha)
    
    common_jd_keywords = jd_keywords.intersection(resume_keywords)
    keyword_match_score = (len(common_jd_keywords) / len(jd_keywords) * 100) if jd_keywords else 0

    job_role_present = target_job_role.lower() in resume_text.lower() if target_job_role else False
    
    # Heuristic ATS format checks
    ats_format_warnings = []
    if len(re.findall(r'[A-Za-z]\.', resume_text)) > 5:
        ats_format_warnings.append("Excessive use of single-letter initials (e.g., 'J. Doe') might confuse some parsers.")
    if re.search(r'\b(Objective|Summary|Skills|Experience|Education)\b', resume_text, re.IGNORECASE) is None:
        ats_format_warnings.append("Resume may lack standard section headers, which can hurt ATS parsing.")

    quantification_status = "Consider adding more quantifiable achievements (numbers, percentages, currency, results)."
    if re.search(r'\d+%|\$\d+(,\d{3})*|\d+\s*(?:million|thousand|k|x|cr)|increased|reduced|achieved|boosted|generated', resume_text, re.IGNORECASE):
        quantification_status = "Resume appears to contain quantifiable achievements. Great!"

    missing_sections = []
    common_sections = ["experience", "education", "skills", "projects", "certifications", "summary"]
    resume_lower = resume_text.lower()
    for section in common_sections:
        if section not in resume_lower:
            missing_sections.append(section.capitalize())

    structured_findings = {
        "keyword_match_score": f"{keyword_match_score:.2f}%",
        "target_job_role_mentioned": job_role_present,
        "ats_format_warnings": ats_format_warnings if ats_format_warnings else ["No obvious formatting warnings found."],
        "quantification_status": quantification_status,
        "missing_common_sections": missing_sections if missing_sections else ["All common sections seem present."],
    }
    return structured_findings

# --- Groq response handler ---
def get_groq_response(resume_text, job_description_text, prompt_template, structured_findings=None, target_job_role=""):
    """
    Sends the resume, job description, and structured findings to the Groq LLM.
    """
    if not client:
        return "Error: Groq client not initialized. Please check your API key."

    # Concatenate all relevant information into the user message
    user_content = f"Resume Content:\n---\n{resume_text}\n---\n\n"
    if job_description_text:
        user_content += f"Job Description:\n---\n{job_description_text}\n---\n\n"
    if target_job_role:
        user_content += f"Target Job Role: {target_job_role}\n\n"
    if structured_findings:
        user_content += f"Structured Analysis Findings (Pre-LLM):\n---\n{structured_findings}\n---\n\n"
    
    # Use the correct, currently available model
    try:
        completion = client.chat.completions.create(
            model="qwen/qwen3-32b", # Corrected model name
            messages=[
                {"role": "system", "content": prompt_template},
                {"role": "user", "content": user_content}
            ],
            temperature=0.1, # Keep low for factual, consistent analysis
            max_tokens=8192, # Max tokens for the LLM's response
            top_p=0.9, # Adjust to a more reasonable value
        )

        

        model_output= completion.choices[0].message.content
        cleaned_output = re.sub(r'<think>.*?</think>\s*', '', model_output, flags=re.DOTALL)
        return cleaned_output

    except Exception as e:
        print(f"Error communicating with Groq API: {str(e)}")
        return f"Error communicating with Groq API: {str(e)}"

# --- API Endpoints ---

@app.route('/analyze_resume', methods=['POST'])
def analyze_resume():
    if 'resume' not in request.files:
        return jsonify({"error": "No resume file provided"}), 400
    
    resume_file = request.files['resume']
    target_job_role = request.form.get('target_job_role', '').strip()
    job_description = request.form.get('job_description', '').strip()

    if not resume_file.filename:
        return jsonify({"error": "No selected file"}), 400

    file_text = extract_text_from_file(resume_file)
    valid, reason = is_valid_resume(file_text)
    if not valid:
        return jsonify({"error": f"Please upload a valid resume. {reason}"}), 400


    if not file_text: # Check for empty string, not just None
        return jsonify({"error": "Failed to extract text from resume. Check file type or content."}), 500

    if not nlp_model:
        return jsonify({"error": "NLP model not loaded. Backend setup issue."}), 500

    structured_findings = perform_structured_analysis(file_text, job_description, nlp_model, target_job_role)

    analysis_prompt_path = os.path.join(os.path.dirname(__file__), "analysis_prompt.txt")
    try:
        with open(analysis_prompt_path, encoding="utf-8") as f:
            prompt_template = f.read()
    except FileNotFoundError:
        prompt_template = """
        You are an expert ATS (Applicant Tracking System) and career advisor. Analyze the provided resume in relation to the given job description (if any) and the target job role. Provide a detailed analysis covering an ATS score (0-100) and actionable feedback.
        """
    
    response_content = get_groq_response(file_text, job_description, prompt_template, structured_findings, target_job_role)
    
    return jsonify({"analysis_results": response_content, "structured_findings": structured_findings})



@app.route('/compare_resumes', methods=['POST'])
def compare_resumes():
    if 'resume' not in request.files:
        return jsonify({"error": "No resume file provided"}), 400
    
    resume_file = request.files['resume']
    target_job_role = request.form.get('target_job_role', '').strip()
    job_description = request.form.get('job_description', '').strip()

    if not resume_file.filename:
        return jsonify({"error": "No selected file"}), 400
    if not target_job_role:
        return jsonify({"error": "Target job role is required"}), 400

    file_text = extract_text_from_file(resume_file)

    valid, reason = is_valid_resume(file_text)
    if not valid:
        return jsonify({"error": f"Please upload a valid resume. {reason}"}), 400

    if not file_text:
        return jsonify({"error": "Failed to extract text from your resume."}), 500

    sample_file_path = os.path.join(os.path.dirname(__file__), "Reference Resume- Fresher.pdf")
    if not os.path.exists(sample_file_path):
        return jsonify({"error": f"Sample resume file not found at: {sample_file_path}. Please ensure it exists."}), 500

    sample_text = extract_text_from_file(sample_file_path)
    if not sample_text:
        return jsonify({"error": "Failed to extract text from sample resume. Check file integrity."}), 500

    if not nlp_model:
        return jsonify({"error": "NLP model not loaded. Backend setup issue."}), 500

    structured_findings_uploaded = perform_structured_analysis(file_text, job_description, nlp_model, target_job_role)
    sample_structured_findings = perform_structured_analysis(sample_text, job_description, nlp_model, target_job_role)
    
    comparison_prompt_template = """
    You are a resume comparison expert. Compare the 'Uploaded Resume' with the 'Sample Resume' in the context of the target job role and job description (if provided). Provide a side-by-side analysis, highlighting strengths and weaknesses of the uploaded resume relative to the sample. Focus on:
    1.  **Overall Comparison & ATS Suitability:** Which resume is generally better suited for the target role?
    2.  **Keyword Matching:** How well does each resume incorporate keywords from the JD/target role?
    3.  **Structure & Formatting:** Compare clarity, standard sections, and ATS-friendliness.
    4.  **Content Quality (Quantification, Action Verbs, Relevancy):** How impactful is the content in each?
    5.  **Actionable Recommendations:** Specific improvements the uploaded resume can make based on the sample's strengths.
    """
    
    # Send both resume texts and the findings to the LLM in a single user message
    combined_content = f"Target Job Role: {target_job_role}\n\nJob Description (if any):\n{job_description}\n\n"
    combined_content += f"--- Your Uploaded Resume ---\n{file_text}\n\n"
    combined_content += f"--- Sample Resume ---\n{sample_text}\n\n"
    combined_content += f"--- Your Uploaded Resume Findings ---\n{structured_findings_uploaded}\n\n"
    combined_content += f"--- Sample Resume Findings ---\n{sample_structured_findings}\n"
    
    response_content = get_groq_response(
        combined_content, # The combined content now serves as the main resume_text input
        "", # job_description_text is now part of the combined content
        comparison_prompt_template
    )

    return jsonify({
        "comparison_results": response_content, 
        "uploaded_structured_findings": structured_findings_uploaded,
        "sample_structured_findings": sample_structured_findings
    })

if __name__ == '__main__':
    # Ensure prompt file exists
    analysis_prompt_path = os.path.join(os.path.dirname(__file__), "analysis_prompt.txt")
    if not os.path.exists(analysis_prompt_path):
        print(f"Creating default '{analysis_prompt_path}' as it was not found.")
        with open(analysis_prompt_path, "w", encoding="utf-8") as f:
            f.write("""
            You are an expert ATS (Applicant Tracking System) and career advisor.
            Analyze the provided resume in relation to the given job description (if any) and the target job role.
            Provide a detailed ATS score (on a scale of 0-100), explaining how it was derived.
            Then, give specific, actionable feedback on how to improve the resume for the target role, covering:
            1.  **Overall ATS Score & Explanation:** Your computed score and reasoning.
            2.  **Keyword Matching:** How well it matches the job description and target role. List missing or weak keywords.
            3.  **Formatting & Readability:** Identify any issues that an ATS or human recruiter might struggle with.
            4.  **Content & Impact:** Suggestions for quantifiable achievements, strong action verbs, and relevancy.
            5.  **Missing Sections/Opportunities:** Suggest any crucial sections or content that could be added.
            6.  **Actionable Checklist:** A concise list of 3-5 top priorities for improvement.

            Be very specific and constructive.
            """)
    
    sample_resume_path = os.path.join(os.path.dirname(__file__), "Reference Resume- Fresher.pdf")
    if not os.path.exists(sample_resume_path):
        print(f"WARNING: '{sample_resume_path}' not found. Please place your sample resume PDF here for comparison functionality.")

    # In development, you can use debug=True. Turn off for production.
    app.run(debug=True, port=5000)