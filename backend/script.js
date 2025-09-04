// --- Event Listeners for Buttons ---
document.getElementById('analyzeBtn').addEventListener('click', () => {
    handleRequest('/analyze_resume');
});

document.getElementById('compareBtn').addEventListener('click', () => {
    handleRequest('/compare_resumes');
});

// --- UI State Management Function ---
function setUIState(isLoading) {
    const loadingEl = document.getElementById('loading');
    const resultsEl = document.getElementById('results');
    const analyzeBtn = document.getElementById('analyzeBtn');
    const compareBtn = document.getElementById('compareBtn');
    const resumeFile = document.getElementById('resumeFile');
    const targetJobRole = document.getElementById('targetJobRole');
    const jobDescription = document.getElementById('jobDescription');

    if (isLoading) {
        loadingEl.style.display = 'block';
        resultsEl.style.display = 'none';
        analyzeBtn.disabled = true;
        compareBtn.disabled = true;
        // Optionally disable input fields to prevent changes
        resumeFile.disabled = true;
        targetJobRole.disabled = true;
        jobDescription.disabled = true;
    } else {
        loadingEl.style.display = 'none';
        resultsEl.style.display = 'block';
        analyzeBtn.disabled = false;
        compareBtn.disabled = false;
        // Re-enable input fields
        resumeFile.disabled = false;
        targetJobRole.disabled = false;
        jobDescription.disabled = false;
    }
}

// --- Main Request Handler Function ---
async function handleRequest(endpoint) {
    const resumeFile = document.getElementById('resumeFile').files[0];
    const targetJobRole = document.getElementById('targetJobRole').value;
    const jobDescription = document.getElementById('jobDescription').value;

    // --- Input Validation ---
    if (!resumeFile) {
        alert("Please upload your resume.");
        return;
    }

    const allowedTypes = [
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    ];
    if (!allowedTypes.includes(resumeFile.type)) {
        alert("Only PDF or DOCX files are allowed.");
        return;
    }

    // Prepare form data for the POST request
    const formData = new FormData();
    formData.append("resume", resumeFile);
    formData.append("target_job_role", targetJobRole);
    formData.append("job_description", jobDescription);

    // Set UI to loading state
    setUIState(true);

    try {
        const response = await fetch(`http://127.0.0.1:5000${endpoint}`, {
            method: "POST",
            body: formData,
        });

        if (!response.ok) {
            // Handle HTTP errors (e.g., 404, 500)
            const errorData = await response.json().catch(() => ({ message: 'Server error' }));
            throw new Error(`Server returned an error: ${errorData.message || response.statusText}`);
        }

        const data = await response.json();

        if (data.error) {
            // Handle errors from the backend response body
            document.getElementById('analysisContent').innerHTML = `<p style="color:red;">❌ ${data.error}</p>`;
        } else {
            // Get the content and convert Markdown to HTML
            const content = data.analysis_results || data.comparison_results;
            const converter = new showdown.Converter();
            const htmlContent = converter.makeHtml(content);
            document.getElementById('analysisContent').innerHTML = htmlContent;
        }
    } catch (error) {
        console.error('Error:', error);
        document.getElementById('analysisContent').innerHTML = `<p style="color:red;">An unexpected error occurred. Please try again. Error: ${error.message}</p>`;
    } finally {
        // Always reset UI state after the request is complete
        setUIState(false);
    }
}