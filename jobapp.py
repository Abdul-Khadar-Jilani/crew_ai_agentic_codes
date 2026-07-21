from crewai import LLM
import dotenv

# Load environment variables (make sure your GEMINI_API_KEY is set in .env)
dotenv.load_dotenv()
# import os
# os.environ["GEMINI_API_KEY"] = "AIzaSyAk9IvzGaelGgJgnaVGv7JEQOtg2p5LbhQ"

# Initialize the LLM
llm = LLM(
    model="gemini/gemini-2.0-flash",
    temperature=0.7,
)

# Call the LLM (use it like a function, not with .call)
response = llm.call("Write a poem about AI in the style of Shakespeare.")

print(response)
