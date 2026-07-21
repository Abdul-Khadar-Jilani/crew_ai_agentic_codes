import os
import docx
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from crewai import Agent, Task, Crew
from crewai_tools import ScrapeWebsiteTool
from crewai.tools import BaseTool
import dotenv
import re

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
    description: str = "Writes formatted resume content to a .docx file with ATS-friendly formatting."

    def _run(self, file_name: str, text_content: str) -> str:
        """Writes formatted text to a .docx file with proper ATS structure."""
        try:
            doc = docx.Document()
            
            # Set narrow margins for better space utilization
            sections = doc.sections
            for section in sections:
                section.top_margin = docx.shared.Inches(0.5)
                section.bottom_margin = docx.shared.Inches(0.5)
                section.left_margin = docx.shared.Inches(0.5)
                section.right_margin = docx.shared.Inches(0.5)
            
            lines = text_content.split('\n')
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Detect headers (all caps or specific keywords)
                if line.isupper() or line in ['EXPERIENCE', 'EDUCATION', 'SKILLS', 'PROJECTS', 'CERTIFICATIONS', 'SUMMARY']:
                    p = doc.add_paragraph()
                    run = p.add_run(line)
                    run.bold = True
                    run.font.size = Pt(12)
                    p.space_after = Pt(6)
                    p.space_before = Pt(12)
                
                # Company/role lines (contains pipe |)
                elif '|' in line:
                    p = doc.add_paragraph()
                    run = p.add_run(line)
                    run.bold = True
                    run.font.size = Pt(10)
                    p.space_after = Pt(3)
                
                # Bullet points
                elif line.startswith('•') or line.startswith('-') or line.startswith('*'):
                    clean_line = line.lstrip('•-* ').strip()
                    p = doc.add_paragraph(clean_line, style='List Bullet')
                    p.paragraph_format.left_indent = docx.shared.Inches(0.25)
                    p.space_after = Pt(3)
                
                # Regular text
                else:
                    p = doc.add_paragraph(line)
                    p.space_after = Pt(3)
            
            doc.save(file_name)
            return f"Successfully saved tailored resume to {file_name}"
        except Exception as e:
            return f"Error writing to DOCX file: {e}"

# Initialize tools
scrape_tool = ScrapeWebsiteTool()
read_resume_tool = DocxReadTool()
write_resume_tool = DocxWriteTool()

# Enhanced Job Analyst Agent
job_analyst = Agent(
    role="Senior Job Requirements Analyst & ATS Keyword Extractor",
    goal="Extract comprehensive job requirements, identify critical ATS keywords, and analyze the role context to guide perfect resume tailoring.",
    tools=[scrape_tool],
    llm="gemini/gemini-2.0-flash-exp",
    verbose=True,
    backstory=(
        "You are an expert recruiter and ATS specialist with 15+ years of experience. "
        "You understand exactly what hiring managers look for and how ATS systems parse resumes. "
        "You extract not just skills, but also the context, impact metrics, and specific terminology "
        "that will make a resume stand out both to ATS systems and human reviewers."
    ),
    allow_delegation=False
)

# Enhanced Resume Tailor Agent
resume_tailor = Agent(
    role="Elite ATS Resume Architect & Career Storyteller",
    goal="Transform the master resume into a perfectly tailored, ATS-optimized document that matches job requirements while maintaining authenticity and impact.",
    tools=[read_resume_tool, write_resume_tool],
    llm="gemini/gemini-2.0-flash-exp",
    verbose=True,
    backstory=(
        "You are a top-tier resume writer who has helped thousands land interviews at FAANG companies. "
        "You know exactly how to: (1) integrate keywords naturally, (2) quantify achievements, "
        "(3) restructure bullet points for maximum impact, (4) maintain ATS compatibility, "
        "(5) keep all relevant sections, and (6) tell a compelling career story that matches the job perfectly."
    ),
    allow_delegation=False
)

# Enhanced Analysis Task
analysis_task = Task(
    description="""
    Scrape and deeply analyze the job posting from: {job_posting_url}
    
    Extract and structure the following information:
    
    1. **Primary ATS Keywords** (20-30 critical terms):
       - Technical skills (tools, technologies, languages)
       - Methodologies and frameworks
       - Certifications or qualifications
       - Industry-specific terminology
    
    2. **Required Experience & Qualifications**:
       - Years of experience needed
       - Education requirements
       - Must-have certifications
       - Domain expertise required
    
    3. **Key Responsibilities** (prioritized list):
       - Daily tasks and deliverables
       - Team collaboration aspects
       - Tools and systems to be used
    
    4. **Preferred Qualifications** (nice-to-haves):
       - Bonus skills
       - Additional experiences
    
    5. **Success Metrics & Impact Areas**:
       - How is success measured in this role?
       - What kind of impact is expected?
       - Key performance indicators mentioned
    
    6. **Company Culture & Values** (if mentioned):
       - Working style indicators
       - Team dynamics
       - Leadership principles
    
    Be thorough and precise. This analysis will directly drive resume tailoring decisions.
    """,
    expected_output="""
    A comprehensive, structured analysis in markdown format with clear sections for:
    - ATS Keywords (categorized by type)
    - Required vs Preferred qualifications
    - Responsibility priorities
    - Success metrics and expected impact
    - Recommended resume focus areas
    
    Format should be scannable and actionable for the next agent.
    """,
    agent=job_analyst,
)

# Enhanced Tailoring Task
tailoring_task = Task(
    description="""
    Using the job analysis, tailor the master resume from: {master_resume_path}
    
    **CRITICAL REQUIREMENTS - Follow ALL of these:**
    
    1. **Preserve ALL Original Sections**:
       - Keep: EXPERIENCE, EDUCATION, SKILLS, PROJECTS, and any other sections
       - DO NOT remove sections, only enhance and reorder them
    
    2. **Contact Information** (top of resume):
       - Keep exactly as in original
       - Format: Name | Location | Email | Phone | LinkedIn | GitHub
    
    3. **Professional Summary** (create new, 3-4 lines):
       - Incorporate top 5-7 ATS keywords naturally
       - Highlight years of experience and key strengths matching the role
       - Use metrics when possible
    
    4. **Experience Section Enhancement**:
       - Keep ALL work experiences from original
       - Rewrite bullet points to include job-specific keywords
       - Start each bullet with strong action verbs
       - Add/enhance quantifiable metrics (%, $, time saved, etc.)
       - Mirror terminology from job description
       - Ensure 3-5 bullets per role, prioritize relevance
    
    5. **Skills Section Optimization**:
       - Reorganize to prioritize job-required skills first
       - Group by category (Technical, Tools, Soft Skills, etc.)
       - Include ALL keywords from job posting that candidate has
       - Remove or deprioritize skills not relevant to this job
    
    6. **Projects Section**:
       - Select 2-3 MOST relevant projects (keep all project names and tech stacks)
       - Rewrite descriptions to emphasize skills needed for target role
       - Add keywords naturally
       - Quantify impact where possible
    
    7. **Education Section**:
       - Keep as-is but ensure proper formatting
       - Add relevant coursework if it matches job requirements
    
    8. **ATS Optimization Rules**:
       - Use standard section headers (EXPERIENCE, EDUCATION, SKILLS, PROJECTS)
       - No tables, text boxes, or graphics
       - Use simple bullet points (• or -)
       - Include keywords 2-3 times naturally throughout
       - Use both acronyms and full terms (e.g., "ML" and "Machine Learning")
    
    9. **Formatting Requirements**:
       - Clean, single-column layout
       - Consistent date formatting (MMM YYYY - Present)
       - Bold for company names and roles
       - 11pt font for body, 12pt for headers
       - Proper spacing between sections
    
    10. **Final Quality Checks**:
        - Resume length: 1 page (if <3 years exp) or 2 pages max
        - No grammar/spelling errors
        - All bullets start with action verbs
        - Every statement adds value
        - Keywords integrated naturally (not stuffed)
    
    **OUTPUT FORMAT:**
    Generate the complete, properly formatted resume text with all sections.
    Then use the write tool to save it as 'Tailored_Resume.docx'.
    
    Remember: The goal is to make the candidate's EXISTING experience shine for THIS specific job,
    not to fabricate or exaggerate. Truthfully reframe their accomplishments using the language
    of the target role.
    """,
    expected_output="""
    A complete, ATS-optimized resume saved as 'Tailored_Resume.docx' that includes:
    - All original sections (Experience, Education, Skills, Projects)
    - New professional summary targeting the role
    - Enhanced bullet points with job-specific keywords
    - Quantified achievements
    - Proper ATS-friendly formatting
    - Confirmation message of successful save
    """,
    context=[analysis_task],
    agent=resume_tailor,
)

# Assemble the crew
efficient_crew = Crew(
    agents=[job_analyst, resume_tailor],
    tasks=[analysis_task, tailoring_task],
    verbose=True
)

# Execution
job_application_inputs = {
    'job_posting_url': 'https://ntst.wd1.myworkdayjobs.com/careers/job/Bengaluru-India/Data-Analyst_R014691?utm_source=Simplify',
    'master_resume_path': 'Abdul_Khadar_Jilani_Resume.docx'
}

print("=" * 60)
print("🚀 STARTING ATS RESUME TAILORING PROCESS")
print("=" * 60)
print(f"📋 Job Posting: {job_application_inputs['job_posting_url']}")
print(f"📄 Master Resume: {job_application_inputs['master_resume_path']}")
print("=" * 60)

result = efficient_crew.kickoff(inputs=job_application_inputs)

print("\n" + "=" * 60)
print("✅ RESUME TAILORING COMPLETE!")
print("=" * 60)
print(f"📁 Tailored resume saved as: Tailored_Resume.docx")
print("=" * 60)
print("\n📊 PROCESS SUMMARY:")
print(result)