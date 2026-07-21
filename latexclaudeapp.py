import os
import re
import json
from crewai import Agent, Task, Crew
from crewai_tools import ScrapeWebsiteTool
from crewai.tools import BaseTool
import dotenv

dotenv.load_dotenv()

# ============================================================================
# CUSTOM TOOLS FOR LATEX MANIPULATION
# ============================================================================

class LatexSectionExtractor(BaseTool):
    name: str = "LaTeX Section Extractor"
    description: str = (
        "Extracts specific sections (EXPERIENCE, SKILLS, PROJECTS) from a LaTeX resume file. "
        "Input: file_path as string. Returns: JSON with section contents."
    )

    def _run(self, file_path: str) -> str:
        """
        Extracts key sections from LaTeX file and returns structured JSON.
        Only extracts sections that typically need modification for job applications.
        """
        try:
            # Validate file exists
            if not os.path.exists(file_path):
                return json.dumps({"error": f"File not found: {file_path}"})
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            sections = {
                "source_file": file_path,
                "sections": {}
            }
            
            # Find EXPERIENCE section
            exp_match = re.search(r'\\section\*\{EXPERIENCE\}(.*?)(?=\\section|\Z)', content, re.DOTALL)
            if exp_match:
                sections["sections"]['experience'] = exp_match.group(1).strip()
            
            # Find SKILLS section
            skills_match = re.search(r'\\section\*\{SKILLS\}(.*?)(?=\\section|\Z)', content, re.DOTALL)
            if skills_match:
                sections["sections"]['skills'] = skills_match.group(1).strip()
            
            # Find PROJECTS section
            proj_match = re.search(r'\\section\*\{PROJECTS\}(.*?)(?=\\section|\Z)', content, re.DOTALL)
            if proj_match:
                sections["sections"]['projects'] = proj_match.group(1).strip()
            
            return json.dumps(sections, indent=2)
            
        except Exception as e:
            return json.dumps({"error": f"Error extracting LaTeX sections: {str(e)}"})


class LatexModificationApplier(BaseTool):
    name: str = "LaTeX Modification Applier"
    description: str = (
        "Applies suggested modifications to a LaTeX file and saves the tailored version. "
        "Input format: JSON string with keys 'original_file', 'output_file', and 'modifications'. "
        "The modifications should include 'skills_additions', 'experience_modifications', 'project_modifications'."
    )

    def _run(self, input_json: str) -> str:
        """
        Applies modifications to LaTeX file.
        Expected input JSON:
        {
            "original_file": "ds.tex",
            "output_file": "tailored_resume.tex",
            "modifications": {
                "skills_additions": ["keyword1", "keyword2"],
                "experience_modifications": [
                    {
                        "original_text": "old bullet point",
                        "modified_text": "new bullet point with keywords"
                    }
                ],
                "project_modifications": [...]
            }
        }
        """
        try:
            # Parse input
            input_data = json.loads(input_json)
            original_file = input_data.get('original_file')
            output_file = input_data.get('output_file', 'tailored_resume.tex')
            mods = input_data.get('modifications', {})
            
            # Validate original file exists
            if not os.path.exists(original_file):
                return json.dumps({
                    "success": False,
                    "error": f"Original file not found: {original_file}"
                })
            
            # Read original LaTeX file
            with open(original_file, 'r', encoding='utf-8') as f:
                latex_content = f.read()
            
            modifications_made = []
            
            # Apply skills additions
            if 'skills_additions' in mods and mods['skills_additions']:
                # Find Programming Languages line
                skills_pattern = r'(\\item \\textbf\{Programming Languages:\}\s*[^\n]+)'
                skills_match = re.search(skills_pattern, latex_content)
                
                if skills_match:
                    original_line = skills_match.group(1)
                    new_skills = ', '.join(mods['skills_additions'])
                    modified_line = original_line.rstrip() + f", {new_skills}"
                    latex_content = latex_content.replace(original_line, modified_line)
                    modifications_made.append(f"Added skills: {new_skills}")
            
            # Apply experience modifications
            if 'experience_modifications' in mods:
                for i, mod in enumerate(mods['experience_modifications']):
                    if 'original_text' in mod and 'modified_text' in mod:
                        # Escape special regex characters but preserve structure
                        original = mod['original_text'].strip()
                        modified = mod['modified_text'].strip()
                        
                        if original in latex_content:
                            latex_content = latex_content.replace(original, modified, 1)
                            modifications_made.append(f"Experience bullet {i+1} modified")
                        else:
                            # Try fuzzy match if exact match fails
                            # Look for the core content without LaTeX commands
                            core_text = re.sub(r'\\textbf\{([^}]+)\}', r'\1', original)
                            if core_text in latex_content:
                                latex_content = latex_content.replace(core_text, modified, 1)
                                modifications_made.append(f"Experience bullet {i+1} modified (fuzzy)")
            
            # Apply project modifications
            if 'project_modifications' in mods:
                for i, mod in enumerate(mods['project_modifications']):
                    if 'original_text' in mod and 'modified_text' in mod:
                        original = mod['original_text'].strip()
                        modified = mod['modified_text'].strip()
                        
                        if original in latex_content:
                            latex_content = latex_content.replace(original, modified, 1)
                            modifications_made.append(f"Project {i+1} modified")
            
            # Save modified LaTeX
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(latex_content)
            
            result = {
                "success": True,
                "output_file": output_file,
                "modifications_applied": len(modifications_made),
                "details": modifications_made
            }
            
            return json.dumps(result, indent=2)
            
        except json.JSONDecodeError as e:
            return json.dumps({"success": False, "error": f"Invalid JSON input: {str(e)}"})
        except Exception as e:
            return json.dumps({"success": False, "error": f"Error applying modifications: {str(e)}"})


# ============================================================================
# INITIALIZE TOOLS AND AGENTS
# ============================================================================

scrape_tool = ScrapeWebsiteTool()
latex_extractor = LatexSectionExtractor()
latex_applier = LatexModificationApplier()

# Job Analyst Agent
job_analyst = Agent(
    role="ATS Keyword Extraction Specialist",
    goal="Extract critical keywords, required skills, and key phrases from job descriptions for ATS optimization.",
    tools=[scrape_tool],
    llm="gemini/gemini-2.0-flash-exp",
    verbose=True,
    backstory=(
        "You are an ATS systems expert who knows exactly which keywords and phrases "
        "applicant tracking systems look for. You extract technical skills, tools, "
        "action verbs, and industry terminology. You provide clear, ranked lists."
    ),
    allow_delegation=False
)

# LaTeX Modifier Agent
latex_modifier = Agent(
    role="LaTeX Resume Optimization Specialist",
    goal="Make minimal, precise modifications to LaTeX resume sections by adding job keywords naturally.",
    tools=[latex_extractor, latex_applier],
    llm="gemini/gemini-2.0-flash-exp",
    verbose=True,
    backstory=(
        "You are a LaTeX expert and resume optimization specialist. You make surgical "
        "changes to resumes - adding keywords to bullet points, reordering skills, "
        "adjusting descriptions. You NEVER rewrite entire sections. You preserve the "
        "candidate's voice while strategically placing keywords for ATS optimization. "
        "You always output valid JSON and use exact text matches from the LaTeX file."
    ),
    allow_delegation=False
)

# ============================================================================
# TASK DEFINITIONS WITH EXPLICIT FILE PASSING
# ============================================================================

keyword_extraction_task = Task(
    description="""
    Scrape and analyze the job posting from: {job_posting_url}
    
    Extract the most critical elements for ATS matching:
    
    1. **Top 20 Keywords** (ranked by importance):
       - Technical skills (Python, SQL, AWS, BigQuery, etc.)
       - Tools and platforms
       - Methodologies (ETL, Machine Learning, etc.)
    
    2. **Required Experience**:
       - Years of experience
       - Specific domains
    
    3. **Key Action Verbs**:
       - Developed, Implemented, Optimized, Architected, etc.
    
    4. **Quantifiable Metrics Patterns**:
       - How success is measured (%, time, scale)
    
    5. **Top 5 Must-Have Requirements**:
       - Non-negotiable skills/experiences
    
    Format as clear, scannable lists for the next agent.
    """,
    expected_output="""
    Structured output with:
    - Top Keywords (1-20, ranked)
    - Required Experience
    - Key Action Verbs (8-10)
    - Metrics Patterns
    - Must-Have Requirements (top 5)
    """,
    agent=job_analyst,
)

latex_modification_task = Task(
    description="""
    You are working with the LaTeX resume file located at: {latex_resume_path}
    The output file should be named: tailored_resume.tex
    
    **STEP 1: Extract Sections**
    Use the LatexSectionExtractor tool with the exact file path: {latex_resume_path}
    This will return JSON with EXPERIENCE, SKILLS, and PROJECTS sections.
    
    **STEP 2: Analyze and Plan Modifications**
    Using the job keywords from the previous task, identify 5-10 targeted changes:
    
    A. **SKILLS Section** (1-2 changes):
       - Add missing keywords from job description
       - Example: If JD mentions "AWS, Redshift" and they're missing, add them
    
    B. **EXPERIENCE Section** (3-5 changes):
       - Select most relevant bullets
       - Add keywords naturally
       - Use job-specific action verbs
       - Enhance metrics
       - Find EXACT text from the LaTeX content
    
    C. **PROJECTS Section** (2-3 changes):
       - Modify descriptions to match job requirements
       - Add relevant keywords
    
    **STEP 3: Create Modification JSON**
    Build a JSON structure with EXACT text from the LaTeX file:
    
    ```json
    {{
      "original_file": "{latex_resume_path}",
      "output_file": "tailored_resume.tex",
      "modifications": {{
        "skills_additions": ["AWS", "Redshift"],
        "experience_modifications": [
          {{
            "original_text": "Developed ETL pipelines by collecting and transforming large-scale IoT data from APIs",
            "modified_text": "Architected scalable ETL pipelines using Python and Apache Airflow, collecting and transforming 10M+ IoT data points from APIs",
            "reason": "Added: Architected, scalable, Apache Airflow, 10M+ metric"
          }}
        ],
        "project_modifications": [
          {{
            "original_text": "Implemented Text-to-SQL Query Functionality",
            "modified_text": "Engineered production-grade Text-to-SQL query engine leveraging NLP and Gemini API",
            "reason": "Added: Engineered, production-grade, NLP, leveraging"
          }}
        ]
      }}
    }}
    ```
    
    **STEP 4: Apply Modifications**
    Use the LatexModificationApplier tool with your JSON structure.
    The tool will:
    - Read from {latex_resume_path}
    - Apply all modifications
    - Save to tailored_resume.tex
    
    **CRITICAL:**
    - Use EXACT text from the LaTeX extraction
    - The original_file must be: {latex_resume_path}
    - Keep modifications minimal (5-10 total)
    - Match text precisely including LaTeX formatting like \\textbf{{}}
    """,
    expected_output="""
    1. Confirmation that sections were extracted from {latex_resume_path}
    2. JSON structure showing all planned modifications
    3. Confirmation from LatexModificationApplier that changes were applied
    4. Summary: "Successfully created tailored_resume.tex with X modifications"
    """,
    context=[keyword_extraction_task],
    agent=latex_modifier,
)

# ============================================================================
# ASSEMBLE AND RUN THE CREW
# ============================================================================

latex_crew = Crew(
    agents=[job_analyst, latex_modifier],
    tasks=[keyword_extraction_task, latex_modification_task],
    verbose=True
)

# ============================================================================
# EXECUTION
# ============================================================================

def tailor_resume(job_url: str, latex_file: str):
    """
    Main function to tailor a LaTeX resume for a specific job.
    
    Args:
        job_url: URL of the job posting
        latex_file: Path to your LaTeX resume file
    """
    
    # Validate inputs
    if not os.path.exists(latex_file):
        print(f"❌ ERROR: LaTeX file not found: {latex_file}")
        print(f"   Current directory: {os.getcwd()}")
        print(f"   Files in directory: {os.listdir('.')}")
        return
    
    print("=" * 80)
    print("🚀 LATEX RESUME TAILORING SYSTEM - TOKEN EFFICIENT MODE")
    print("=" * 80)
    print(f"📋 Job Posting: {job_url}")
    print(f"📄 LaTeX Resume: {latex_file}")
    print(f"📁 Current Directory: {os.getcwd()}")
    print(f"✅ File exists: {os.path.exists(latex_file)}")
    print("=" * 80)
    print("\n⚡ ADVANTAGE: Modifying only necessary sections (70-80% token savings)")
    print("📌 Target sections: EXPERIENCE, SKILLS, PROJECTS")
    print("🎯 Strategy: Surgical modifications, not complete rewrites\n")
    print("=" * 80)
    
    # Prepare inputs with explicit file paths
    job_application_inputs = {
        'job_posting_url': job_url,
        'latex_resume_path': latex_file  # Explicitly passed to all tasks
    }
    
    # Run the crew
    try:
        result = latex_crew.kickoff(inputs=job_application_inputs)
        
        print("\n" + "=" * 80)
        print("✅ RESUME TAILORING COMPLETE!")
        print("=" * 80)
        
        # Check if output file was created
        if os.path.exists('tailored_resume.tex'):
            print("📁 Output files:")
            print("   ✅ tailored_resume.tex (Modified LaTeX source)")
            print("\n📝 To compile to PDF:")
            print("   Option 1: pdflatex tailored_resume.tex")
            print("   Option 2: Upload to Overleaf (https://www.overleaf.com/)")
            print("   Option 3: Use VS Code with LaTeX Workshop extension")
        else:
            print("⚠️ Output file not created. Check the logs above.")
        
        print("=" * 80)
        print("\n📊 MODIFICATIONS SUMMARY:")
        print(result)
        print("\n" + "=" * 80)
        print("💡 TIP: Compare ds.tex with tailored_resume.tex to see changes")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ ERROR during execution: {str(e)}")
        print("Check the logs above for details.")


if __name__ == "__main__":
    # Example usage
    tailor_resume(
        job_url='https://www.amazon.jobs/en/jobs/3081645/data-analyst-emsx',
        latex_file='ds.tex'
    )