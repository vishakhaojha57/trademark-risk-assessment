import json
import os
import sys
import argparse
from datetime import datetime
from typing import Dict, Any, List

# Ensure we can import from the current directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import custom modules
from parse_trademark import parse_trademark_document
from retrieve_tmep import TmepRetriever
from detect_issues import IssueDetectorLLM
from citation_validator import CitationValidator
from risk_scoring import RiskScorer

class ReportGenerator:
    """
    Orchestrates the Trademark Risk Assessment pipeline and generates the final report.
    """

    def __init__(self, output_dir: str = "../reports"):
        """
        Initializes the report generator.
        Args:
            output_dir (str): Directory where reports will be saved.
        """
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def run_assessment(self, input_file: str) -> Dict[str, Any]:
        """
        Runs the full assessment pipeline:
        1. Parse Document
        2. Retrieve Context (TMEP)
        3. Detect Issues (LLM)
        4. Validate Citations
        5. Score Risks
        
        Returns:
            Dict[str, Any]: The complete assessment data.
        """
        print(f"Starting assessment for: {input_file}")

        # 1. Parse
        print("Parsing trademark document...")
        parsed_data = parse_trademark_document(input_file)
        
        # 2. Retrieve Context
        # Using simple keyword search for relevant TMEP sections based on mark + goods
        print("Retrieving relevant TMEP sections...")
        retriever = TmepRetriever()
        query_terms = f"{parsed_data.get('mark_name', '')} {parsed_data.get('goods_services', '')}"
        
        # We fetch a few top sections to form the context window
        retrieved_context = retriever.search(query_terms, limit=5)
        
        # 3. Detect Issues (LLM)
        print("Detecting potential issues...")
        detector = IssueDetectorLLM()
        # Takes parsed data and the retrieved context
        raw_issues = detector.detect_issues(parsed_data, retrieved_context)
        
        # 4. Validate Citations
        print("Validating legal citations...")
        validator = CitationValidator()
        # Checks if citations in raw_issues actually exist in retrieved_context
        verified_issues = validator.validate_citations(raw_issues, retrieved_context)
        
        # 5. Score Issues
        print("Scoring risk factors...")
        scorer = RiskScorer()
        scored_issues = scorer.score_issues(verified_issues)

        # Calculate aggregated risk stats
        max_score = 0
        if scored_issues:
            max_score = max([i['total_score'] for i in scored_issues])
        
        # Determine overall risk level (simple logic based on max individual issue score)
        overall_risk = "Low"
        if max_score >= 17:
            overall_risk = "High"
        elif max_score >= 9:
            overall_risk = "Medium"
        
        # Assemble final data structure
        assessment_data = {
            "metadata": {
                "timestamp": datetime.now().isoformat(),
                "input_file": input_file
            },
            "parsed_data": parsed_data,
            "retrieved_context": retrieved_context,
            "issues": scored_issues,
            "summary": {
                "overall_risk_level": overall_risk,
                "max_risk_score": max_score,
                "total_issues_found": len(scored_issues)
            }
        }
        
        return assessment_data

    def save_report(self, data: Dict[str, Any], format: str = "markdown"):
        """
        Saves the assessment report to disk.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_filename = f"report_{timestamp}"
        
        if format.lower() == "json":
            output_path = os.path.join(self.output_dir, f"{base_filename}.json")
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
            print(f"JSON report saved to: {output_path}")
            
        elif format.lower() == "markdown":
            output_path = os.path.join(self.output_dir, f"{base_filename}.md")
            self._write_markdown(data, output_path)
            print(f"Markdown report saved to: {output_path}")

    def _write_markdown(self, data: Dict[str, Any], path: str):
        """
        Helper to generate Markdown content.
        """
        parsed = data.get("parsed_data", {})
        summary = data.get("summary", {})
        issues = data.get("issues", [])

        lines = []
        lines.append(f"# Trademark Risk Assessment Report")
        lines.append(f"**Date:** {data['metadata']['timestamp']}")
        lines.append(f"**File:** {data['metadata']['input_file']}")
        lines.append("---")
        
        # Executive Summary
        lines.append("## 1. Executive Summary")
        lines.append(f"**Overall Risk Level:** {summary.get('overall_risk_level', 'Unknown')}")
        lines.append(f"**Max Issue Score:** {summary.get('max_risk_score', 0)}")
        lines.append(f"**Total Issues Detected:** {summary.get('total_issues_found', 0)}")
        
        # Application Details
        lines.append("\n## 2. Application Details")
        lines.append(f"- **Mark:** {parsed.get('mark_name', 'N/A')}")
        lines.append(f"- **Class:** {parsed.get('class_id', 'N/A')}")
        lines.append(f"- **Goods/Services:** {parsed.get('goods_services', 'N/A')}")
        
        # Detailed Analysis
        lines.append("\n## 3. detailed Risk Analysis")
        
        if not issues:
            lines.append("No significant issues detected based on the provided context.")
        
        for idx, issue in enumerate(issues, 1):
            risk_level = issue.get('risk_level', 'Unknown')
            total_score = issue.get('total_score', 0)
            name = issue.get('issue', 'Unnamed Issue')
            citations = issue.get('related_tmep_sections', [])
            
            lines.append(f"### Issue {idx}: {name}")
            lines.append(f"**Risk Level:** {risk_level} (Score: {total_score}/20)")
            
            # Reasoning
            # 'original_data' contains the reasoning from LLM
            reasoning = issue.get('original_data', {}).get('reasoning', 'No reasoning provided.')
            lines.append(f"\n**Legal Reasoning:**\n{reasoning}")

            # Factors breakdown
            factors = issue.get('factors', {})
            lines.append("\n**Risk Factors Breakdown:**")
            lines.append(f"- Likelihood of Rejection: {factors.get('likelihood_of_rejection', '-')}/5")
            lines.append(f"- Ease of Overcoming: {factors.get('ease_of_overcoming', '-')}/5")
            lines.append(f"- Precedent Strength: {factors.get('legal_precedent_strength', '-')}/5")
            lines.append(f"- Time/Cost Impact: {factors.get('time_cost_implications', '-')}/5")
            
            # Citations
            if citations:
                lines.append(f"\n**TMEP Citations:** {', '.join(citations)}")
            
            lines.append("\n---\n")

        # Disclaimer
        lines.append("\n## Disclaimer")
        lines.append("> This report is generated by an AI assistant for informational purposes only.")
        lines.append("> It does not constitute legal advice. Please consult a qualified attorney for official guidance.")

        with open(path, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines))

def main():
    parser = argparse.ArgumentParser(description="Generate a Trademark Risk Assessment Report.")
    parser.add_argument("input_file", help="Path to the trademark text file.")
    parser.add_argument("--format", choices=["json", "markdown", "both"], default="markdown", help="Output format.")
    
    args = parser.parse_args()
    
    # Initialize generator
    # Assuming standard structure where reports dir is sibling to data dir
    # Adjusted output dir relative to script for consistency
    # script_dir = os.path.dirname(os.path.abspath(__file__))
    # project_root = os.path.dirname(os.path.dirname(script_dir)) # Up from src -> data -> root
    # reports_dir = os.path.join(project_root, "reports")

    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    reports_dir = os.path.join(project_root, "reports")
    generator = ReportGenerator(output_dir=reports_dir)
    
    # Run pipeline
    try:
        data = generator.run_assessment(args.input_file)
        
        if args.format == "both":
            generator.save_report(data, "json")
            generator.save_report(data, "markdown")
        else:
            generator.save_report(data, args.format)

    except Exception as e:
        print(f"Error generating report: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
