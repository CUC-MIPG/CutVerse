import os
import json
from ..llm.run_llm import run_llm
from ..prompt_templates.renderer import render_template

class TodoMdRefiner:
    def __init__(self,
        model: str = "gpt-4o",
        max_tokens: int = 1024,
        api_keys: dict = {"OPENAI_API_KEY": "sk-your-openai-api-key"},
    ):
        """
        Initialize the formatter with the path to the prompt template.
        The template file should contain a placeholder (e.g., {steps}) where the trajectory steps will be inserted.
        """
        self.system_prompt = "You are a specialized Todo.md formatter.\
            I will provide you with a list of sequential steps (a “trajectory”) and a user's task. \
            Your task is to refine and transform these steps into a structured Markdown to-do list. \
            You should strictly follow the rules in the message."
        self.template = self._load_template()
        self.model = model
        self.max_tokens = max_tokens
        self.api_keys = api_keys

    def _load_template(self) -> str:
        """
        Load and return the contents of the prompt template file.
        """
        # Jinja2 template path for the Todo.md refiner prompt
        return "todomd_refiner/prompt.txt"

    def format_trajectory(self, trajectory: list, task: str) -> str:
        """
        Convert the parsed trajectory (a list of steps) into a formatted markdown string.
        Each step is turned into an unchecked todo item.
        
        Args:
            trajectory (list): List of trajectory steps as strings.
            
        Returns:
            str: The final prompt with the steps inserted.
        """
        # Create markdown for each step. You can adjust the format if needed.
        steps_markdown = "\n".join([f"{step.strip()}" for step in trajectory])
        return render_template(self.template, trajectory=steps_markdown, task=task)


    def send_to_agent(self, prompt: str) -> str:
        """
        Send the generated prompt to the GPT agent and return the result.
        This is a placeholder function; replace it with your actual agent call.
        
        Args:
            prompt (str): The complete prompt built from the template and trajectory.
            
        Returns:
            str: The GPT agent response (todo.md content).
        """

        # Generate response and token usage
        vlm_response, token_usage = run_llm(
            messages=prompt,
            system=self.system_prompt,
            llm=self.model,
            max_tokens=self.max_tokens,
            temperature=0,
            api_keys=self.api_keys,
        )
        
        return vlm_response
    
    
    def run(self, trajectory: list, task: str, logging_dir: str = "./cache") -> str:
        """
        Process the trajectory by formatting it with the prompt template and then sending it
        to the GPT agent in the agentic flow.
        
        Args:
            trajectory (list): List of trajectory steps as strings.
            task (str): The user's task.
            
        Returns:
            str: The response from the GPT agent (formatted todo.md content).
        """
        prompt = self.format_trajectory(trajectory, task)
        
        # Write the logged data to a file in JSON format.
        log_file_path = os.path.join(logging_dir, "send_to_todomdrefiner.log")
        with open(log_file_path, "w") as log_file:
            json.dump([{"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}], log_file, 
                    ensure_ascii=False, indent=4)
        
        response = self.send_to_agent(prompt)
        return response


# Example usage:
if __name__ == "__main__":
    # Example trajectory steps
    trajectory = [
        "Step [1]: I need to click on the 'Google' text;",
        "Step [2]: I need to click on the search bar to enter a search query or URL;",
        "Step [3]: I need to type 'youtube.com' in the browser's address bar to visit the main page of Liziqi on YouTube;",
        "Step [4]: I need to type 'youtube.com' in the address bar to visit the main page of YouTube;",
        "Step [5]: I need to press the ENTER key to navigate to the YouTube website;",
        "Step [6]: I need to click on the search bar to search for 'liziqi' on YouTube;",
        "Step [7]: I need to type 'liziqi' in the search bar to search for Liziqi's main page on YouTube;",
        "Step [8]: I need to press the ENTER key to execute the search for 'liziqi' on YouTube;",
        "Step [9]: I need to click on the profile picture to visit the main page of Li Ziqi on YouTube;",
        "Step [10]: To activate the excel sheet, I need to click on 'insert' text;",
        "Step [11]: To record the views of Liziqi's videos, I need to start by labeling the column in the Excel sheet. I need to type 'Viewers/M' in cell A1;",
        "Step [12]: I need to press the ENTER key to move to the next cell in Excel after entering data;",
        "Step [13]: I need to type '16' in the Excel sheet to record the number of views of Liziqi's video;",
        "Step [14]: I need to press the ENTER key to confirm the entry of '16' in the Excel sheet;",
        "Step [15]: I need to type '16' in cell A3 of the Excel sheet to record the views of Liziqi's video;",
        "Step [16]: I need to press the ENTER key to confirm the entry of '16' in the Excel sheet;"
    ]
    task = "I need to search for Lebron James's video views on YouTube and record them in an Excel sheet."
    
    formatter = TodoMdRefiner()
    result = formatter.run(trajectory, task)
    print("result", result)
    with open("./todo.md", "w") as f:
        f.write(result)
