import json
import os
import re
from typing import List, Dict, Any, Optional

class LLMClient:
    """
    Abstract interface for LLM interactions.
    This can be replaced with specific implementations for OpenAI, Google Vertex AI, etc.
    Current implementation is a placeholder that simulates a call or prints the prompt.
    """
    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-pro"):
        self.api_key = api_key or os.getenv("LLM_API_KEY")
        self.model = model

    def generate_content(self, prompt: str) -> str:
        """
        Sends the prompt to the LLM and returns the text response.
        In a real scenario, this would make an API call.
        """
        # Placeholder for actual API call logic
        # For demonstration purposes, this raises an error if no key is present,
        # prompting the user to implement the specific client logic.
        if not self.api_key:
             # If no API key, we return a mock response for testing flow without cost
             return json.dumps([
                 {
                     "issue_name": "Mock Issue",
                     "related_tmep_sections": ["1202.01"],
                     "reasoning": "This is a mock response because no API key was provided."
                 }
             ])
        
        # Integration point for actual LLM SDK (e.g., google.generativeai or openai)
        # return client.generate(prompt)
        raise NotImplementedError("LLM API integration required. Please implement generate_content.")

class IssueDetectorLLM:
    """
    Identifies potential trademark issues using LLM reasoning based on TMEP guidelines.
    """

    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm_client = llm_client or LLMClient()

    def _construct_prompt(self, trademark_data: Dict[str, Any], tmep_texts: List[str]) -> str:
        """
        Constructs the prompt for the LLM.
        """
        # Clean and format trademark data for the prompt
        tm_info = json.dumps(trademark_data, indent=2)
        
        # Format TMEP sections
        tmep_context = "\n\n".join([f"--- TMEP SECTION ---\n{text}" for text in tmep_texts])

        prompt = f"""You are an expert Trademark Examining Attorney. Your task is to identify potential legal issues with a trademark application based ONLY on the provided TMEP sections.

### TRADEMARK APPLICATION DATA
{tm_info}

### RELEVANT TMEP SECTIONS
{tmep_context}

### INSTRUCTIONS
1. Analyze the trademark application data against the provided TMEP sections.
2. Identify any potential grounds for refusal or requirements (e.g., descriptiveness, likelihood of confusion, indefinite identification).
3. For each issue, provide:
   - "issue_name": A concise name for the legal issue (e.g., "Merely Descriptive", "Indefinite Goods/Services").
   - "related_tmep_sections": A list of Section IDs from the provided text that support this issue.
   - "reasoning": A detailed explanation of why the issue applies, citing specific facts from the application and rules from the TMEP text.
4. Do NOT assign risk levels (Low/Medium/High).
5. Do NOT make a final registration conclusion.
6. Only use the provided TMEP sections for your reasoning. If the provided sections do not indicate an issue, do not invent one.
7. Return the output as a JSON list of objects.

### OUTPUT FORMAT (JSON ONLY)
[
  {{
    "issue_name": "string",
    "related_tmep_sections": ["string", "string"],
    "reasoning": "string"
  }}
]
"""
        return prompt

    def detect_issues(self, trademark_data: Dict[str, Any], relevant_tmep_sections: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """
        Detects issues using the LLM.

        Args:
            trademark_data (Dict[str, Any]): Parsed trademark data.
            relevant_tmep_sections (List[Dict[str, str]]): List of TMEP section dictionaries (must contain 'content' and 'id').

        Returns:
            List[Dict[str, Any]]: A list of detected issues.
        """
        # Extract text content from sections for the prompt
        tmep_texts = [f"Section {s.get('id', 'Unknown')}: {s.get('content', '')}" for s in relevant_tmep_sections]
        
        if not tmep_texts:
            return [] # No guidelines to check against

        prompt = self._construct_prompt(trademark_data, tmep_texts)
        
        response_text = self.llm_client.generate_content(prompt)
        
        return self._parse_llm_response(response_text)

    def _parse_llm_response(self, response_text: str) -> List[Dict[str, Any]]:
        """
        Parses the LLM's JSON response.
        """
        try:
            # Clean up potential markdown code blocks
            clean_text = re.sub(r'```json\s*|\s*```', '', response_text).strip()
            
            data = json.loads(clean_text)
            
            if isinstance(data, list):
                # Validate structure of each item
                valid_issues = []
                for item in data:
                    if all(k in item for k in ["issue_name", "related_tmep_sections", "reasoning"]):
                        valid_issues.append(item)
                return valid_issues
            elif isinstance(data, dict) and "issues" in data:
                return data["issues"]
            else:
                return []
                
        except json.JSONDecodeError:
            print(f"Error decoding LLM response: {response_text}", file=sys.stderr)
            return []
        except Exception as e:
            print(f"Error parsing LLM response: {e}", file=sys.stderr)
            return []

if __name__ == "__main__":
    # Example usage for testing
    import sys
    
    # Mock data if run directly
    mock_tm_data = {
        "mark_name": "Apple",
        "goods_services": "Fresh fruit",
        "class_id": "31"
    }
    
    mock_tmep = [
        {"id": "1202.01", "content": "A mark is merely descriptive if it describes an ingredient, quality, characteristic, function, feature, purpose, or use of the specified goods or services."}
    ]

    detector = IssueDetectorLLM()
    issues = detector.detect_issues(mock_tm_data, mock_tmep)
    print(json.dumps(issues, indent=2))
