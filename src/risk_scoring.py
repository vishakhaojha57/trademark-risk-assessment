import sys
import json
import re
from enum import Enum
from typing import Dict, List, Any, Tuple

class RiskLevel(Enum):
    LOW = "Low"
    MEDIUM_LOW = "Medium-Low"
    MEDIUM = "Medium"
    MEDIUM_HIGH = "Medium-High"
    HIGH = "High"

class RiskScorer:
    """
    Calculates detailed risk scores for trademark issues based on four key legal factors.
    """

    # Scoring Factors:
    # 1. Likelihood of USPTO Rejection (1=Low, 5=Absolute Bar)
    # 2. Ease of Overcoming Objection (1=Easy Disclaim/Consent, 5=Impossible)
    # 3. Legal Precedent Strength (1=Weak/Novel, 5=Well-Settled)
    # 4. Time/Cost Implications (1=Minimal, 5=Extensive Litigation)

    # Heuristic mapping for common issues to factor scores (Rejection, Overcoming, Precedent, TimeCost)
    # This acts as a lookup table since we cannot use an LLM for scoring.
    ISSUE_SCORING_MAP = {
        "descriptive": (3, 3, 4, 3),        # Merely descriptive - can often be overcome with Secondary Meaning
        "generic": (5, 5, 5, 5),            # Generic terms - Absolute bar, very high risk
        "likelihood of confusion": (4, 4, 4, 5), # 2(d) citation - expensive to argue, high risk
        "surname": (3, 2, 3, 2),            # Primarily merely a surname
        "geographic": (3, 3, 3, 3),         # Geographically descriptive/misdescriptive
        "scandalous": (4, 4, 2, 4),         # Scandalous/Immoral - Subjective but risky
        "disparaging": (4, 4, 2, 4),        # Disparaging - Subjective
        "functional": (5, 5, 5, 5),         # Functional - Absolute bar for trade dress/product design
        "license": (1, 1, 1, 1),            # Licensing issues - typically low bar
        "specimen": (2, 1, 2, 1),           # Specimen refusal - usually fixable
        "translation": (2, 1, 2, 1),        # Translation required
        "consent": (2, 2, 2, 2),            # Consent agreement potential
        "acquired distinctiveness": (3, 3, 3, 3) # 2(f) claim needed
    }

    # Default scores if issue type is unknown
    DEFAULT_SCORES = (3, 3, 3, 3) 

    def _determine_risk_level(self, total_score: int) -> str:
        """
        Maps the total score to a risk level category.
        Range: 4 (Min) to 20 (Max)
        """
        if total_score >= 17:
            return RiskLevel.HIGH.value
        elif total_score >= 13:
            return RiskLevel.MEDIUM_HIGH.value
        elif total_score >= 9:
            return RiskLevel.MEDIUM.value
        elif total_score >= 5:
            return RiskLevel.MEDIUM_LOW.value
        else:
            return RiskLevel.LOW.value

    def _get_factor_scores(self, issue_text: str) -> Tuple[int, int, int, int]:
        """
        Derives factor scores based on keywords in the issue text.
        Returns: (rejection, overcoming, precedent, time_cost)
        """
        issue_lower = issue_text.lower()
        
        # Check against our map
        for key, scores in self.ISSUE_SCORING_MAP.items():
            if key in issue_lower:
                return scores
        
        return self.DEFAULT_SCORES

    def score_issues(self, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Processes a list of issues and appends risk scoring data to each.

        Args:
            issues (List[Dict[str, Any]]): List of issues (e.g., from detect_issues.py).
                                          Expects 'issue_name' or 'type' fields.

        Returns:
            List[Dict[str, Any]]: Structured list of scored issues.
        """
        scored_results = []

        for issue in issues:
            # Determine the text to analyze (issue_name, type, or description)
            issue_text = issue.get("issue_name") or issue.get("type", "") or issue.get("message", "")
            
            # 1. Get Factor Scores
            r_score, o_score, p_score, t_score = self._get_factor_scores(issue_text)

            # 2. Calculate Total Score
            total_score = r_score + o_score + p_score + t_score

            # 3. Determine Risk Level
            level = self._determine_risk_level(total_score)

            # Create structured output
            scored_issue = {
                "issue": issue_text,
                "original_data": issue, # Keep original context
                "factors": {
                    "likelihood_of_rejection": r_score,
                    "ease_of_overcoming": o_score,
                    "legal_precedent_strength": p_score,
                    "time_cost_implications": t_score
                },
                "total_score": total_score,
                "risk_level": level
            }
            scored_results.append(scored_issue)

        return scored_results

def main():
    """
    CLI interface for risk scoring.
    Reads JSON list of issues from stdin and outputs scored issues JSON.
    """
    try:
        input_data = None
        if not sys.stdin.isatty():
             input_data = sys.stdin.read()
        elif len(sys.argv) > 1:
            with open(sys.argv[1], 'r') as f:
                input_data = f.read()
        
        if not input_data:
            print("Usage: python risk_scoring.py < issues.json", file=sys.stderr)
            sys.exit(1)

        data = json.loads(input_data)
        
        # Handle different input structures (list of issues vs wrapper dict)
        issues_list = []
        if isinstance(data, list):
            issues_list = data
        elif isinstance(data, dict):
            # Check for common wrappers
            issues_list = data.get("issues") or data.get("detected_issues") or []
        
        scorer = RiskScorer()
        results = scorer.score_issues(issues_list)
        
        # Output struct
        output = {
            "scored_issues": results,
            "overall_risk_summary": {
                "highest_risk": max([r["total_score"] for r in results]) if results else 0,
                "riskier_issues_count": len([r for r in results if r["total_score"] >= 13])
            }
        }

        print(json.dumps(output, indent=4))

    except json.JSONDecodeError:
        print("Error: Invalid JSON input.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
