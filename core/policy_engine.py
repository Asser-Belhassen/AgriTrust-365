import sqlite3
import json
from datetime import datetime
from typing import Dict, Any, Optional
from dataclasses import dataclass

@dataclass
class PolicyRule:
    version_id: str
    rule_name: str
    value: Any
    valid_from: str
    valid_to: Optional[str]

class PolicyEngine:
    """
    The 'Time Machine' for Business Rules.
    Retrieves the exact rule set that was active at any given point in time.
    """
    
    def __init__(self, db_path="data/sonbla.db"):
        self.db_path = db_path

    def get_rules_at_date(self, target_date: datetime = None) -> Dict[str, Any]:
        """
        Fetch all rules active at a specific date.
        If target_date is None, fetches current active rules.
        """
        if target_date is None:
            target_date = datetime.now()
            
        target_iso = target_date.isoformat()
        
        rules = {}
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                # Query: Find rules where valid_from <= target <= valid_to (or valid_to is null)
                # We order by valid_from DESC to get the latest applicable version if overlaps exist (though overlaps should be prevented)
                cursor = conn.execute("""
                    SELECT rule_name, value_json, version_id 
                    FROM policy_versions 
                    WHERE valid_from <= ? 
                    AND (valid_to IS NULL OR valid_to >= ?)
                    ORDER BY valid_from ASC
                """, (target_iso, target_iso))
                
                rows = cursor.fetchall()
                
                for row in rows:
                    try:
                        # Attempt to parse JSON/numeric value
                        val = json.loads(row['value_json'])
                    except:
                        val = row['value_json'] # Fallback to string
                        
                    rules[row['rule_name']] = val
                    
        except Exception as e:
            print(f"[PolicyEngine] Error fetching rules: {e}")
            # Fallback defaults if DB fails
            return {
                "hail_sensitivity": 0.7,
                "drought_days_limit": 21,
                "flood_mm_limit": 50
            }
            
        return rules

    def update_rule(self, rule_name: str, new_value: Any, author_id: str, reason: str) -> str:
        """
        Safely updates a rule by closing the old version and creating a new one.
        Returns the new version_id.
        """
        now = datetime.now()
        now_iso = now.isoformat()
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                # 1. 'Close' the current active rule
                conn.execute("""
                    UPDATE policy_versions 
                    SET valid_to = ? 
                    WHERE rule_name = ? AND valid_to IS NULL
                """, (now_iso, rule_name))
                
                # 2. Serialize value
                if isinstance(new_value, (dict, list, bool, int, float)):
                    val_str = json.dumps(new_value)
                else:
                    val_str = str(new_value)

                # 3. Create new version
                new_version_id = f"v_{int(now.timestamp())}_{rule_name}"
                
                conn.execute("""
                    INSERT INTO policy_versions 
                    (version_id, rule_name, rule_type, value_json, valid_from, author_id, change_reason)
                    VALUES (?, ?, 'dynamic', ?, ?, ?, ?)
                """, (new_version_id, rule_name, val_str, now_iso, author_id, reason))
                
                return new_version_id
                
        except Exception as e:
            print(f"[PolicyEngine] Error updating rule: {e}")
            raise e
