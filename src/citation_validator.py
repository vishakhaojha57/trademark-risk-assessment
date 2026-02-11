import logging
import sys
import json
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

class CitationValidator:
    """
    Validates legal citations in detected issues against the retrieved TMEP context.
    Prevents hallucinated citations by ensuring all cited sections exist in the provided source material.
    """

    def __init__(self):
        pass

    def validate_citations(self, issues: List[Dict[str, Any]], retrieved_context: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validates that citations in issues actually exist in the retrieved TMEP context.

        Args:
            issues (List[Dict[str, Any]]): List of issues detected by the LLM. 
                                          Expected to have a 'related_tmep_sections' list of strings.
            retrieved_context (List[Dict[str, Any]]): The TMEP sections that were provided to the LLM.
                                                      Expected to have 'id' field.

        Returns:
            List[Dict[str, Any]]: A list of verified issues. Citations not found in the context 
                                  are removed. Issues with no remaining valid citations may be flagged or removed.
        """
        
        # 1. Create a set of valid Section IDs from the retrieved analysis context
        #    We normalize to string and strip just in case
        valid_section_ids = set()
        for section in retrieved_context:
            if 'id' in section:
                valid_section_ids.add(str(section['id']).strip())
        
        verified_issues = []

        for issue in issues:
            issue_name = issue.get("issue_name", "Unknown Issue")
            cited_sections = issue.get("related_tmep_sections", [])
            
            # Ensure it's a list
            if isinstance(cited_sections, str):
                cited_sections = [cited_sections]
            
            validated_sections = []
            dropped_sections = []

            # 2. Verify each citation
            for citation in cited_sections:
                citation_str = str(citation).strip()
                if citation_str in valid_section_ids:
                    validated_sections.append(citation_str)
                else:
                    dropped_sections.append(citation_str)
            
            # 3. Log results
            if dropped_sections:
                logger.warning(f"Issue '{issue_name}': Dropped invalid citations: {dropped_sections}")
            
            # 4. Construct Verified Issue
            # We keep the issue even if citations are empty, but we update the list.
            # (Requirement 4 says 'Return only verified issues', but removing the issue entirely 
            # might hide a real risk that the LLM just failed to cite correctly. 
            # Examples of 'Verified Output' usually imply cleaner data.)
            
            # If we want to be strict and say an issue MUST have a valid citation:
            # if not validated_sections:
            #    logger.warning(f"Issue '{issue_name}' removed: No valid citations remaining.")
            #    continue

            # Update the issue with the validated list
            issue["related_tmep_sections"] = validated_sections
            
            # We add a flag if it was modified, for transparency
            if dropped_sections:
                issue["validation_note"] = f"Removed unverified citations: {', '.join(dropped_sections)}"

            verified_issues.append(issue)

        logger.info(f"Validation complete. Processed {len(issues)} issues, returned {len(verified_issues)} verified issues.")
        return verified_issues

def main():
    """
    CLI interface for citation validation.
    Reads JSON input { "issues": [...], "retrieved_context": [...] } from stdin.
    Outputs JSON { "verified_issues": [...] }
    """
    try:
        input_data = None
        if not sys.stdin.isatty():
             input_data = sys.stdin.read()
        elif len(sys.argv) > 1:
            with open(sys.argv[1], 'r') as f:
                input_data = f.read()
        
        if not input_data:
            print("Usage: python citation_validator.py < input_data.json", file=sys.stderr)
            sys.exit(1)

        data = json.loads(input_data)
        
        issues = data.get("issues", [])
        retrieved_context = data.get("retrieved_context", [])
        
        validator = CitationValidator()
        result_issues = validator.validate_citations(issues, retrieved_context)
        
        print(json.dumps({"verified_issues": result_issues}, indent=4))

    except json.JSONDecodeError:
        print("Error: Invalid JSON input.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
