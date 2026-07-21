# First, let's install the necessary libraries
#!pip install crewai==0.30.11 crewai_tools==0.2.6 python-docx -q

import os
import docx
from crewai import Agent, Task, Crew
from crewai_tools import ScrapeWebsiteTool
from crewai.tools import BaseTool
import dotenv
# ---
# STEP 1: SETUP YOUR API KEYS
# ---
# IMPORTANT: Set your API keys as environment variables.
# This is a secure way to handle your credentials.
# For Gemini, you can get a key from Google AI Studio.
# For Serper, you can get a free key from https://serper.dev for the search tool.

# os.environ["OPENAI_API_KEY"] = "YOUR_GEMINI_API_KEY" # Use this for Gemini
# os.environ["SERPER_API_KEY"] = "YOUR_SERPER_API_KEY" # Not strictly needed for this script, but good practice

# If you are using a local LLM, you can configure it like this:
# os.environ["OPENAI_API_BASE"] = 'http://localhost:11434/v1'
# os.environ["OPENAI_MODEL_NAME"] = 'openhermes'
# os.environ["OPENAI_API_KEY"] = 'NA'

# For this example, we'll assume Gemini is being used via the OPENAI_API_KEY variable
# CrewAI uses the OPENAI_API_KEY env variable for many models, including Gemini.
# Ensure you have your Google Generative AI key in an environment variable
# named OPENAI_API_KEY for this script to work.

# ---
# STEP 2: DEFINE CUSTOM TOOLS
# ---
# We need tools to read your master resume and to write the new, tailored resume.
dotenv.load_dotenv()
class DocxReadTool(BaseTool):
    name: str = "Read Resume from DOCX"
    description: str = "Reads the full text content from a .docx resume file."

    def _run(self, file_path: str) -> str:
        """Reads content from a .docx file."""
        try:
            doc = docx.Document(file_path)
            full_text = [para.text for para in doc.paragraphs]
            return '\n'.join(full_text)
        except Exception as e:
            return f"Error reading DOCX file: {e}"

class DocxWriteTool(BaseTool):
    name: str = "Write Resume to DOCX"
    description: str = "Writes the given text content to a .docx file."

    def _run(self, file_name: str, text_content: str) -> str:
        """Writes text to a .docx file."""
        try:
            doc = docx.Document()
            # Split content by newlines and add as separate paragraphs
            for line in text_content.split('\n'):
                doc.add_paragraph(line)
            doc.save(file_name)
            return f"Successfully saved tailored resume to {file_name}"
        except Exception as e:
            return f"Error writing to DOCX file: {e}"

# ---
# STEP 3: INITIALIZE TOOLS AND AGENTS
# ---

# Initialize the tools
scrape_tool = ScrapeWebsiteTool()
read_resume_tool = DocxReadTool()
write_resume_tool = DocxWriteTool()

# Define the Job Analyst Agent
# This agent's job is to analyze the job posting and extract key information.
job_analyst = Agent(
    role="Job Requirements Analyst",
    goal="Scrape a job posting and meticulously extract all key skills, qualifications, and responsibilities.",
    tools=[scrape_tool],
    llm="gemini/gemini-2.0-flash",
    # llm parameter can be used to specify a model, e.g., from Ollama
    # llm=Ollama(model="openhermes"),
    verbose=True,
    backstory=(
        "You are an expert at dissecting job descriptions. Your sole focus is to read a webpage and pull out the "
        "most critical information a job applicant needs to know. You ignore all fluff and focus only on the hard requirements."
    ),
    allow_delegation=False
)

# Define the Resume Tailor Agent
# This agent rewrites the resume based on the analyst's findings.
resume_tailor = Agent(
    role="ATS Resume Optimization Specialist",
    goal="Tailor a master resume to perfectly match the extracted job requirements, optimizing it for ATS and human recruiters. Then, save the final version as a DOCX file.",
    tools=[read_resume_tool, write_resume_tool],
    llm="gemini/gemini-2.0-flash",
    verbose=True,
    backstory=(
        "You are a master wordsmith and career coach who transforms generic resumes into powerful, targeted applications. "
        "You understand how to select the most relevant projects and skills, weave in keywords naturally, and "
        "refine descriptions to highlight a candidate's strengths for a specific job."
    ),
    allow_delegation=False
)

# ---
# STEP 4: DEFINE THE TASKS
# ---

# Task 1: Analyze the job posting
analysis_task = Task(
    description="Scrape the content from the job posting URL: {job_posting_url}. Then, analyze the text to extract a structured list of the most important skills, experiences, and qualifications required for the role. Focus on technical skills, soft skills, and specific responsibilities mentioned.",
    expected_output="A clean, bulleted markdown list detailing the key requirements of the job. For example: \n- Key Skill: Python\n- Experience: 3+ years in data analysis\n- Responsibility: Develop ETL pipelines",
    agent=job_analyst,
)

# Task 2: Tailor and save the resume
tailoring_task = Task(
    description=(
        "Read the content from the master resume at '{master_resume_path}'. "
        "Using the list of job requirements from the analysis task, rewrite and tailor the resume. "
        "Follow these steps:\n"
        "1. **Select Content**: From the master resume, choose the 2-3 most relevant projects and a curated list of skills that directly match the job requirements.\n"
        "2. **Refine Project Descriptions**: Rewrite the bullet points for the selected projects to incorporate keywords and phrasing from the job requirements. Quantify achievements where possible.\n"
        "3. **Assemble**: Combine the tailored project descriptions, the relevant skills.\n"
        "4. **Save**: Use the write tool to save the final, complete resume text as a DOCX file named 'Tailored_Resume.docx'."
    ),
    expected_output="A confirmation message stating that the tailored resume has been successfully saved to 'Tailored_Resume.docx'.",
    context=[analysis_task], # This task depends on the output of the analysis_task
    agent=resume_tailor,
)

# ---
# STEP 5: ASSEMBLE AND RUN THE CREW
# ---

# Assemble the crew
efficient_crew = Crew(
    agents=[job_analyst, resume_tailor],
    tasks=[analysis_task, tailoring_task],
    verbose=True # Set to True for detailed, step-by-step logging
)

# Define the inputs for the execution
# **IMPORTANT**:
# 1. Replace the URL with the job posting you want to apply for.
# 2. Make sure you have a 'master_resume.docx' file in the same directory as this script.
job_application_inputs = {
    'job_posting_url': 'https://ntst.wd1.myworkdayjobs.com/careers/job/Bengaluru-India/Data-Analyst_R014691?utm_source=Simplify',
    'master_resume_path': 'Abdul_Khadar_Jilani_Resume.docx'
}

# Kick off the crew!
print("========================================")
print("Starting the Resume Tailoring Process...")
print(f"Job Posting URL: {job_application_inputs['job_posting_url']}")
print(f"Master Resume: {job_application_inputs['master_resume_path']}")
print("========================================")

result = efficient_crew.kickoff(inputs=job_application_inputs)

print("\n\n========================================")
print("Resume Tailoring Process Finished!")
print("========================================")
print("Final Result:\n")
print(result)
