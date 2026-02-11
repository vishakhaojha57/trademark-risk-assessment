import re
import json
import sys
import os
from typing import Dict, Optional, Any

def parse_trademark_document(file_path: str) -> Dict[str, Any]:
    """
    Parses a trademark document from a text file and extracts structured data.

    Args:
        file_path (str): The path to the text file containing the trademark application/document.

    Returns:
        Dict[str, Any]: A dictionary containing the extracted fields:
            - mark_name (str or None)
            - goods_services (str or None)
            - class_id (str or None)
            - raw_text (str): The full content of the file for reference.
    """
    
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"The file {file_path} does not exist.")

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except UnicodeDecodeError:
        # Fallback to latin-1 if utf-8 fails
        with open(file_path, 'r', encoding='latin-1') as f:
            content = f.read()

    # Initialize extracted data
    extracted_data = {
        "mark_name": None,
        "goods_services": None,
        "class_id": None,
        "raw_text": content # optional: keep raw text if needed for downstream
    }

    # Extract Mark Name
    # Patterns: "Mark: <name>", "Trademark: <name>", "Mark Name: <name>"
    mark_match = re.search(r'(?:Mark|Trademark|Mark Name)\s*[:]\s*(.+)', content, re.IGNORECASE)
    if mark_match:
        extracted_data["mark_name"] = mark_match.group(1).strip()

    # Extract Class
    # Patterns: "Class: <id>", "International Class: <id>", "Class <id>"
    # prioritizing explicit labels
    class_match = re.search(r'(?:International\s+)?Class\s*[:]?\s*(\d{1,3})', content, re.IGNORECASE)
    if class_match:
        extracted_data["class_id"] = class_match.group(1).strip()

    # Extract Goods and Services
    # Patterns: "Goods/Services: <desc>", "Description: <desc>", "Goods and Services: <desc>"
    # identifying start of section and taking text until next major section or end of file
    gs_pattern = r'(?:Goods(?:\s*and|/|&)\s*Services|Description)\s*[:]\s*(.+?)(?=\n\s*(?:Mark|Class|Owner|Filing)|$)'
    gs_match = re.search(gs_pattern, content, re.IGNORECASE | re.DOTALL)
    
    if gs_match:
        extracted_data["goods_services"] = gs_match.group(1).strip()

    return extracted_data

def main():
    """
    Main function to run the parser from the command line.
    Usage: python parse_trademark.py <path_to_trademark_file>
    """
    if len(sys.argv) < 2:
        print("Usage: python parse_trademark.py <path_to_trademark_file>")
        sys.exit(1)

    file_path = sys.argv[1]
    
    try:
        result = parse_trademark_document(file_path)
        # Output as JSON to stdout for integration with other tools
        print(json.dumps(result, indent=4))
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
