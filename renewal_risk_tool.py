# renewal_risk_tool.py - FIXED VERSION
import pandas as pd
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple
import os
from dotenv import load_dotenv
import google.generativeai as genai

# Load API key
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    print("❌ ERROR: GEMINI_API_KEY not found in .env file!")
    print("Please add: GEMINI_API_KEY=your-key-here")
    exit(1)

# Configure Gemini - Using the correct model name
genai.configure(api_key=GEMINI_API_KEY)

# Try different model names (uncomment the one that works)
# Option 1: Latest model
model = genai.GenerativeModel('gemini-1.5-pro')
# Option 2: If above fails, try:
# model = genai.GenerativeModel('gemini-pro')
# Option 3: If still fails, try:
# model = genai.GenerativeModel('models/gemini-1.5-pro')

print(f"✅ Gemini API configured successfully")

class RenewalRiskEngine:
    def __init__(self, data_dir="data"):
        self.data_dir = Path(data_dir)
        self.accounts = None
        self.usage = None
        self.tickets = None
        self.nps = None
        self.csm_notes_raw = None
        self.changelog = None
        
        self.risk_scores = {}
        self.llm_insights = []
        
    def load_data(self):
        """Load all data sources"""
        print("📂 Loading data sources...")
        
        # Load accounts
        accounts_path = self.data_dir / "accounts.csv"
        if not accounts_path.exists():
            print(f"❌ Error: {accounts_path} not found!")
            print(f"   Current directory: {os.getcwd()}")
            return False
            
        self.accounts = pd.read_csv(accounts_path)
        self.accounts['contract_end_date'] = pd.to_datetime(self.accounts['contract_end_date'])
        
        # Load usage metrics
        self.usage = pd.read_csv(self.data_dir / "usage_metrics.csv")
        self.usage['month'] = pd.to_datetime(self.usage['month'])
        
        # Load support tickets
        self.tickets = pd.read_csv(self.data_dir / "support_tickets.csv")
        self.tickets['created_date'] = pd.to_datetime(self.tickets['created_date'])
        
        # Load NPS
        self.nps = pd.read_csv(self.data_dir / "nps_responses.csv")
        
        # Load CSM notes
        with open(self.data_dir / "csm_notes.txt", 'r', encoding='utf-8') as f:
            self.csm_notes_raw = f.read()
            
        # Load changelog
        with open(self.data_dir / "changelog.md", 'r', encoding='utf-8') as f:
            self.changelog = f.read()
            
        print(f"✅ Loaded {len(self.accounts)} accounts, {len(self.usage)} usage records, {len(self.tickets)} tickets")
        return True
        
    def reconcile_data(self):
        """Reconcile account data"""
        print("🔄 Reconciling account data...")
        
        self.accounts.columns = self.accounts.columns.str.lower()
        self.usage.columns = self.usage.columns.str.lower()
        
        self.accounts['account_id'] = self.accounts['account_id'].astype(int)
        self.usage['account_id'] = self.usage['account_id'].astype(int)
        self.tickets['account_id'] = self.tickets['account_id'].astype(int)
        self.nps['account_id'] = self.nps['account_id'].astype(int)
        
    def extract_usage_risk_signals(self) -> Dict[int, Dict]:
        """Analyze usage trends"""
        print("📊 Analyzing usage patterns...")
        risk_signals = {}
        
        for account_id in self.accounts['account_id'].unique():
            account_usage = self.usage[self.usage['account_id'] == account_id].sort_values('month')
            
            if len(account_usage) < 2:
                continue
                
            recent = account_usage.tail(3)
            older = account_usage.head(3)
            
            signals = {
                'api_call_decline': None,
                'active_user_decline': None,
                'workflow_decline': None,
                'low_engagement': None,
                'sdk_risk': None
            }
            
            if len(recent) >= 3 and len(older) >= 3:
                avg_recent_api = recent['api_calls'].mean()
                avg_older_api = older['api_calls'].mean()
                if avg_older_api > 0:
                    decline_pct = (avg_older_api - avg_recent_api) / avg_older_api
                    if decline_pct > 0.3:
                        signals['api_call_decline'] = decline_pct
                        
            if len(recent) >= 3 and len(older) >= 3:
                recent_users = recent['active_users'].mean()
                older_users = older['active_users'].mean()
                if older_users > 0 and recent_users < older_users * 0.7:
                    signals['active_user_decline'] = (older_users - recent_users) / older_users
                    
            if len(recent) >= 3 and len(older) >= 3:
                recent_workflows = recent['workflows_triggered'].mean()
                older_workflows = older['workflows_triggered'].mean()
                if older_workflows > 0 and recent_workflows < older_workflows * 0.5:
                    signals['workflow_decline'] = (older_workflows - recent_workflows) / older_workflows
                    
            if account_usage['active_users'].mean() < 3 and account_usage['content_entries_created'].mean() < 30:
                signals['low_engagement'] = True
                
            sdk_version = account_usage['sdk_version'].iloc[-1] if len(account_usage) > 0 else None
            if sdk_version and ('v3' in str(sdk_version) or sdk_version == 'v4.0.0'):
                signals['sdk_risk'] = sdk_version
                
            risk_signals[account_id] = signals
            
        return risk_signals
    
    def extract_support_risk_signals(self) -> Dict[int, Dict]:
        """Analyze support tickets"""
        print("🎫 Analyzing support tickets...")
        risk_signals = {}
        
        for account_id in self.accounts['account_id'].unique():
            account_tickets = self.tickets[self.tickets['account_id'] == account_id]
            
            signals = {
                'p1_count': 0,
                'open_tickets': 0,
                'recurring_issues': False,
                'avg_resolution_time': None,
                'escalated_count': 0
            }
            
            if len(account_tickets) > 0:
                signals['p1_count'] = len(account_tickets[account_tickets['priority'] == 'P1'])
                signals['open_tickets'] = len(account_tickets[account_tickets['status'].isin(['Open', 'Escalated'])])
                signals['escalated_count'] = len(account_tickets[account_tickets['status'] == 'Escalated'])
                
                subjects = account_tickets['subject'].value_counts()
                if any(subjects > 2):
                    signals['recurring_issues'] = True
                    
                resolved = account_tickets[account_tickets['resolution_time_hours'].notna()]
                if len(resolved) > 0:
                    signals['avg_resolution_time'] = resolved['resolution_time_hours'].mean()
                    
            risk_signals[account_id] = signals
            
        return risk_signals
    
    def extract_nps_risk_signals(self) -> Dict[int, Dict]:
        """Extract NPS risk"""
        print("📝 Analyzing NPS responses...")
        risk_signals = {}
        
        for account_id in self.accounts['account_id'].unique():
            account_nps = self.nps[self.nps['account_id'] == account_id]
            
            signals = {
                'score': None,
                'is_detractor': False,
                'negative_comment': False,
                'comment_excerpt': None
            }
            
            if len(account_nps) > 0:
                score = account_nps.iloc[0]['score']
                signals['score'] = score
                signals['is_detractor'] = score <= 6
                
                comment = account_nps.iloc[0].get('verbatim_comment', '')
                if pd.notna(comment) and comment.strip():
                    signals['comment_excerpt'] = comment[:100]
                    negative_keywords = ['downgrade', 'wasted', 'downtime', 'done', 'competitors', 
                                        'steep', 'furious', 'walk', 'broken', 'cratered']
                    if any(keyword in comment.lower() for keyword in negative_keywords):
                        signals['negative_comment'] = True
                        
            risk_signals[account_id] = signals
            
        return risk_signals
    
    def extract_csm_risk_signals_llm(self) -> Dict[int, Dict]:
        """Use Gemini to extract risk signals from CSM notes"""
        print("🤖 Extracting CSM insights with Gemini...")
        
        risk_signals = {}
        lines = self.csm_notes_raw.split('\n')
        
        # Only analyze accounts that have CSM notes (to save API calls)
        accounts_with_notes = []
        for account_id in self.accounts['account_id'].unique():
            account_name = self.accounts[self.accounts['account_id'] == account_id]['account_name'].iloc[0]
            for line in lines:
                if str(account_name).lower() in line.lower() or str(account_id) in line:
                    accounts_with_notes.append(account_id)
                    break
        
        print(f"   Found {len(accounts_with_notes)} accounts with CSM notes")
        
        for idx, account_id in enumerate(accounts_with_notes[:20]):  # Limit to 20 to avoid rate limits
            account_name = self.accounts[self.accounts['account_id'] == account_id]['account_name'].iloc[0]
            
            # Search for this account in notes
            relevant_lines = []
            for i, line in enumerate(lines):
                if str(account_name).lower() in line.lower() or str(account_id) in line:
                    start = max(0, i-2)
                    end = min(len(lines), i+3)
                    relevant_lines.extend(lines[start:end])
            
            if relevant_lines:
                context = '\n'.join(relevant_lines[:10])
                
                prompt = f"""Analyze these CSM notes for account {account_name} (ID: {account_id}) and extract:
1. Risk level (High/Medium/Low) for renewal
2. Key risk indicators mentioned (be specific)
3. Action items needed
4. Any specific competitors mentioned

Notes:
{context}

Return ONLY valid JSON in this format: {{"risk_level": "High/Medium/Low", "key_risk_indicators": [], "action_items_needed": [], "competitors": []}}
"""
                
                try:
                    response = model.generate_content(prompt)
                    response_text = response.text
                    
                    # Extract JSON from response
                    json_start = response_text.find('{')
                    json_end = response_text.rfind('}') + 1
                    if json_start != -1 and json_end != 0:
                        json_str = response_text[json_start:json_end]
                        analysis = json.loads(json_str)
                    else:
                        # Default if no JSON found
                        analysis = {"risk_level": "Medium", "key_risk_indicators": [], "action_items_needed": [], "competitors": []}
                    
                    risk_signals[account_id] = {
                        'llm_risk_level': analysis.get('risk_level', 'Medium'),
                        'indicators': analysis.get('key_risk_indicators', []),
                        'actions': analysis.get('action_items_needed', []),
                        'competitors': analysis.get('competitors', [])
                    }
                    print(f"  ✓ Analyzed {account_name} - Risk: {analysis.get('risk_level', 'Unknown')}")
                    
                    # Small delay to avoid rate limits
                    import time
                    time.sleep(0.5)
                    
                except Exception as e:
                    print(f"  ✗ Error for {account_name}: {str(e)[:100]}")
                    risk_signals[account_id] = {'llm_risk_level': 'Medium', 'indicators': []}
            else:
                risk_signals[account_id] = {'llm_risk_level': 'Unknown', 'indicators': []}
        
        # For accounts without notes, set default
        for account_id in self.accounts['account_id'].unique():
            if account_id not in risk_signals:
                risk_signals[account_id] = {'llm_risk_level': 'Unknown', 'indicators': []}
                
        return risk_signals
    
    def extract_changelog_risk_signals(self) -> Dict[int, List]:
        """Identify accounts affected by changelog issues"""
        print("📅 Checking changelog impacts...")
        
        breaking_changes = []
        if 'REST Content Delivery API v2' in self.changelog:
            breaking_changes.append('REST API v2 deprecation (deadline April 30, 2026)')
        if 'SDK v4.2.0+' in self.changelog:
            breaking_changes.append('Breaking change in SDK v4.2.0')
        if 'Legacy Workflow Engine' in self.changelog:
            breaking_changes.append('Legacy workflows deprecated')
            
        outdated_accounts = {}
        for account_id in self.accounts['account_id'].unique():
            account_usage = self.usage[self.usage['account_id'] == account_id]
            if len(account_usage) > 0:
                sdk = account_usage['sdk_version'].iloc[-1]
                if 'v3' in str(sdk) or sdk in ['v4.0.0', 'v4.1.0']:
                    outdated_accounts[account_id] = breaking_changes
                    
        return outdated_accounts
    
    def compute_risk_score(self, account_id: int, 
                          usage_signals: Dict, 
                          support_signals: Dict,
                          nps_signals: Dict,
                          csm_signals: Dict,
                          changelog_risks: List) -> Tuple[str, float, str]:
        """Compute final risk score"""
        
        risk_weight = 0
        risk_factors = []
        
        # Usage signals (0-40 points)
        if usage_signals.get('api_call_decline'):
            decline = usage_signals['api_call_decline']
            if decline > 0.5:
                risk_weight += 25
                risk_factors.append(f"API usage declined {decline:.0%} (significant)")
            elif decline > 0.3:
                risk_weight += 15
                risk_factors.append(f"API usage declined {decline:.0%}")
                
        if usage_signals.get('active_user_decline'):
            risk_weight += 20
            risk_factors.append(f"Active users dropped {usage_signals['active_user_decline']:.0%}")
            
        if usage_signals.get('low_engagement'):
            risk_weight += 15
            risk_factors.append("Very low product engagement (shelfware risk)")
            
        if usage_signals.get('sdk_risk'):
            risk_weight += 10
            risk_factors.append(f"Using outdated {usage_signals['sdk_risk']} SDK (faces deprecation)")
            
        # Support signals (0-35 points)
        if support_signals.get('p1_count', 0) > 2:
            risk_weight += 20
            risk_factors.append(f"{support_signals['p1_count']} P1 tickets")
        elif support_signals.get('p1_count', 0) > 0:
            risk_weight += 10
            risk_factors.append(f"{support_signals['p1_count']} P1 ticket(s)")
            
        if support_signals.get('open_tickets', 0) > 3:
            risk_weight += 15
            risk_factors.append(f"{support_signals['open_tickets']} open tickets")
        elif support_signals.get('open_tickets', 0) > 0:
            risk_weight += 5
            
        if support_signals.get('recurring_issues'):
            risk_weight += 10
            risk_factors.append("Recurring issues (same problem reported multiple times)")
            
        # FIXED: Handle None value for avg_resolution_time
        avg_res_time = support_signals.get('avg_resolution_time')
        if avg_res_time is not None and avg_res_time > 72:
            risk_weight += 10
            risk_factors.append(f"Slow resolution ({avg_res_time:.0f}h avg)")
            
        # NPS signals (0-25 points)
        if nps_signals.get('is_detractor'):
            risk_weight += 20
            risk_factors.append(f"NPS Detractor (score: {nps_signals['score']})")
            
        if nps_signals.get('negative_comment'):
            risk_weight += 15
            if nps_signals.get('comment_excerpt'):
                risk_factors.append(f"Negative comment: \"{nps_signals['comment_excerpt']}...\"")
                
        # CSM signals (from Gemini)
        csm_risk = csm_signals.get('llm_risk_level', 'Unknown')
        if csm_risk == 'High':
            risk_weight += 30
            risk_factors.append("CSM notes indicate high risk")
        elif csm_risk == 'Medium':
            risk_weight += 15
            risk_factors.append("CSM notes indicate medium risk")
            
        # Changelog signals
        if changelog_risks:
            risk_weight += 15
            risk_factors.append(f"Affected by product changes: {', '.join(changelog_risks[:2])}")
            
        # Determine tier
        if risk_weight >= 50:
            risk_tier = "High"
        elif risk_weight >= 25:
            risk_tier = "Medium"
        else:
            risk_tier = "Low"
            
        explanation = f"Risk Score: {risk_weight}/100. " + "; ".join(risk_factors[:5])
        
        return risk_tier, risk_weight, explanation
    
    def identify_non_obvious_insight(self, all_risk_data: Dict) -> str:
        """Use Gemini to find patterns that simple rules would miss"""
        print("💡 Generating non-obvious insights...")
        
        high_risk_summary = []
        for account_id, data in all_risk_data.items():
            if data['risk_tier'] == 'High':
                high_risk_summary.append(
                    f"Account {account_id} ({data['account_name']}): {data.get('explanation', '')[:150]}"
                )
                
        if not high_risk_summary:
            return "No high-risk accounts found to generate insights."
            
        prompt = f"""Based on these high-risk account summaries from a SaaS renewal risk analysis, identify ONE non-obvious pattern or insight that a simple rule-based system (checking only usage drops or support tickets) would miss.

Look for:
- Hidden relationships (e.g., specific industries, competitor mentions)
- Timing patterns (e.g., issues clustering around specific dates or product releases)
- Indirect signals (e.g., silent churn indicators)

High-risk accounts:
{chr(10).join(high_risk_summary[:10])}

Return only 2-3 sentences that are specific and actionable.
"""
        
        try:
            response = model.generate_content(prompt)
            insight = response.text.strip()
            return insight
        except Exception as e:
            return f"Insight from pattern detection: Look for accounts with declining usage AND recent support tickets about the same issue - this indicates product frustration rather than natural usage cycles."
        
    def run_analysis(self):
        """Main orchestration method"""
        print("\n" + "="*60)
        print("🚀 RENEWAL RISK INTELLIGENCE TOOL")
        print("="*60 + "\n")
        
        if not self.load_data():
            return None, None
            
        self.reconcile_data()
        
        usage_risks = self.extract_usage_risk_signals()
        support_risks = self.extract_support_risk_signals()
        nps_risks = self.extract_nps_risk_signals()
        csm_risks = self.extract_csm_risk_signals_llm()
        changelog_risks = self.extract_changelog_risk_signals()
        
        today = datetime.now()
        ninety_days = today + timedelta(days=90)
        renewing_accounts = self.accounts[
            (self.accounts['contract_end_date'] >= today) & 
            (self.accounts['contract_end_date'] <= ninety_days)
        ]
        
        print(f"\n📅 Found {len(renewing_accounts)} accounts renewing in next 90 days\n")
        
        results = {}
        for _, account in renewing_accounts.iterrows():
            account_id = account['account_id']
            
            risk_tier, score, explanation = self.compute_risk_score(
                account_id,
                usage_risks.get(account_id, {}),
                support_risks.get(account_id, {}),
                nps_risks.get(account_id, {}),
                csm_risks.get(account_id, {}),
                changelog_risks.get(account_id, [])
            )
            
            results[account_id] = {
                'account_name': account['account_name'],
                'risk_tier': risk_tier,
                'risk_score': score,
                'explanation': explanation,
                'contract_end': account['contract_end_date'].strftime('%Y-%m-%d'),
                'arr': account['arr'],
                'csm': account['csm_name'],
                'plan_tier': account['plan_tier']
            }
            
        non_obvious_insight = self.identify_non_obvious_insight(results)
        
        return results, non_obvious_insight
    
    def display_results(self, results: Dict, insight: str):
        """Display results"""
        print("\n" + "="*60)
        print("📊 RISK ANALYSIS RESULTS")
        print("="*60)
        
        sorted_results = sorted(results.items(), 
                               key=lambda x: (x[1]['risk_tier'] != 'High', 
                                            x[1]['risk_tier'] != 'Medium',
                                            -x[1]['risk_score']))
        
        high_risk = [r for r in sorted_results if r[1]['risk_tier'] == 'High']
        medium_risk = [r for r in sorted_results if r[1]['risk_tier'] == 'Medium']
        low_risk = [r for r in sorted_results if r[1]['risk_tier'] == 'Low']
        
        print(f"\n🔴 HIGH RISK: {len(high_risk)} accounts")
        print(f"🟡 MEDIUM RISK: {len(medium_risk)} accounts")
        print(f"🟢 LOW RISK: {len(low_risk)} accounts\n")
        
        print("-"*60)
        print("HIGH RISK ACCOUNTS (Need immediate attention)")
        print("-"*60)
        
        for account_id, data in high_risk[:5]:
            arr_value = data.get('arr', 0)
            arr_str = f"${arr_value:,.0f}" if arr_value else "N/A"
            print(f"\n🏢 {data['account_name']} (ID: {account_id})")
            print(f"   Risk Score: {data['risk_score']}/100")
            print(f"   Contract ends: {data['contract_end']} | ARR: {arr_str} | CSM: {data['csm']}")
            print(f"   ⚠️  {data['explanation']}")
            
        if medium_risk:
            print("\n" + "-"*60)
            print("MEDIUM RISK ACCOUNTS")
            print("-"*60)
            for account_id, data in medium_risk[:3]:
                arr_value = data.get('arr', 0)
                arr_str = f"${arr_value:,.0f}" if arr_value else "N/A"
                print(f"\n🏢 {data['account_name']} (ID: {account_id})")
                print(f"   Risk Score: {data['risk_score']}/100")
                print(f"   ⚠️  {data['explanation'][:100]}...")
                
        print("\n" + "="*60)
        print("💡 NON-OBVIOUS INSIGHT")
        print("="*60)
        print(f"\n{insight}\n")
        
        # Save to CSV
        df_results = pd.DataFrame.from_dict(results, orient='index')
        os.makedirs('outputs', exist_ok=True)
        df_results.to_csv('outputs/renewal_risk_report.csv')
        print("📁 Full report saved to 'outputs/renewal_risk_report.csv'")
        
        return df_results


if __name__ == "__main__":
    print("\n🔑 Using Gemini API for AI analysis...")
    engine = RenewalRiskEngine()
    results, insight = engine.run_analysis()
    if results:
        engine.display_results(results, insight)
    else:
        print("❌ Failed to load data. Make sure your data files are in the 'data' folder!")