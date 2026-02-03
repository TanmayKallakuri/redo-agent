"""
Attorney Recommendation System - Demo MVP
Created for MIP meeting demo
Shows: Similar case retrieval + Bias detection + AI recommendation
"""

import streamlit as st
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

# Data URLs (from your existing config.py)
DEFAULT_DATA_URL = "https://raw.githubusercontent.com/redoio/offenses_data/main/data/demographics.csv"
PRIOR_COMMITMENTS_URL = "https://raw.githubusercontent.com/redoio/offenses_data/main/data/prior_commitments.csv"
CURRENT_COMMITMENTS_URL = "https://raw.githubusercontent.com/redoio/offenses_data/main/data/current_commitments.csv"

# Simple data loader
@st.cache_data(show_spinner=False)
def load_data_from_urls(demo_url, current_url, prior_url):
    """Load data from URLs"""
    demographics_df = pd.read_csv(demo_url)
    current_df = pd.read_csv(current_url)
    prior_df = pd.read_csv(prior_url)
    return demographics_df, current_df, prior_df

# ==============================================================================
# FEATURE EXTRACTION
# ==============================================================================

@dataclass
class CaseFeatures:
    """5-dimensional feature space for similarity"""
    offense_severity: float  # 0-1 based on table
    violent_proportion: float  # Is current offense violent
    prior_count_norm: float  # Log-normalized prior count
    age_norm: float  # Age normalized
    sentence_severity: float  # Sentence length normalized
    
    def to_array(self) -> np.ndarray:
        return np.array([
            self.offense_severity,
            self.violent_proportion,
            self.prior_count_norm,
            self.age_norm,
            self.sentence_severity
        ])

class SimpleFeatureExtractor:
    """Extract features from case data"""
    
    TABLE_SEVERITY = {
        'A': 1.0,   # Most serious
        'B': 0.9,
        'C': 0.8,
        'D': 0.6,
        'E': 0.4,
        'F': 0.2,   # Least serious
    }
    
    def extract(self, case: pd.Series, prior_counts: Optional[Dict] = None) -> CaseFeatures:
        """Extract features from a case"""

        # Offense severity
        table = str(case.get('Table', 'F')).strip().upper()
        offense_severity = self.TABLE_SEVERITY.get(table, 0.2)

        # Violent proportion
        is_violent = table in ['A', 'B', 'C']
        violent_proportion = 1.0 if is_violent else 0.0

        # Prior count - use precomputed dict for speed
        if prior_counts is not None and 'cdcno' in case.index:
            prior_count = prior_counts.get(case['cdcno'], 0)
        else:
            prior_count = 0
        prior_count_norm = np.log1p(prior_count) / np.log(50)
        
        # Age
        age = case.get('age_at_offense', 30)
        if pd.isna(age):
            age = 30
        age_norm = max(0, min(1, (float(age) - 18) / 62))
        
        # Sentence severity
        sentence_months = case.get('aggregate sentence in months', 0)
        if pd.isna(sentence_months):
            sentence_months = 0
        sentence_severity = np.log1p(float(sentence_months)) / np.log(1200)
        
        return CaseFeatures(
            offense_severity=offense_severity,
            violent_proportion=violent_proportion,
            prior_count_norm=prior_count_norm,
            age_norm=age_norm,
            sentence_severity=sentence_severity
        )

# ==============================================================================
# SIMILARITY SEARCH
# ==============================================================================

def compute_cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """Compute cosine similarity between two vectors"""
    if np.linalg.norm(vec1) == 0 or np.linalg.norm(vec2) == 0:
        return 0.0
    return np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))

def find_similar_cases(
    new_case_features: CaseFeatures,
    demographics_df: pd.DataFrame,
    feature_column: str = 'feature_vector',
    top_k: int = 10,
    county_filter: Optional[str] = None
) -> pd.DataFrame:
    """Find top-k most similar cases"""
    
    new_vec = new_case_features.to_array()
    
    # Apply county filter if specified
    candidates = demographics_df.copy()
    if county_filter:
        candidates = candidates[
            candidates['controlling case sentencing county'] == county_filter
        ]
    
    # Compute similarities
    def sim_score(row):
        if feature_column not in row or pd.isna(row[feature_column]).any():
            return 0.0
        return compute_cosine_similarity(new_vec, row[feature_column])
    
    candidates['similarity'] = candidates.apply(sim_score, axis=1)
    
    # Get top-k
    top_similar = candidates.nlargest(top_k, 'similarity')
    
    return top_similar

# ==============================================================================
# BIAS DETECTION
# ==============================================================================

def compute_odds_ratio(
    similar_cases: pd.DataFrame,
    ethnicity_1: str,
    ethnicity_2: str,
    outcome_col: str = 'Third Striker'
) -> Dict:
    """Compute odds ratio for bias detection"""
    
    # Filter to two groups
    group1 = similar_cases[similar_cases['ethnicity'] == ethnicity_1]
    group2 = similar_cases[similar_cases['ethnicity'] == ethnicity_2]
    
    n1, n2 = len(group1), len(group2)
    
    if n1 < 3 or n2 < 3:
        return {
            'error': 'Insufficient data for bias analysis',
            'group1_size': n1,
            'group2_size': n2
        }
    
    # Count outcomes
    g1_yes = (group1[outcome_col] == 'YES').sum() if outcome_col in group1.columns else 0
    g1_no = n1 - g1_yes
    g2_yes = (group2[outcome_col] == 'YES').sum() if outcome_col in group2.columns else 0
    g2_no = n2 - g2_yes
    
    # Avoid division by zero
    if g1_no == 0 or g2_no == 0 or g1_yes == 0 or g2_yes == 0:
        # Add continuity correction
        g1_yes += 0.5
        g1_no += 0.5
        g2_yes += 0.5
        g2_no += 0.5
    
    # Calculate odds ratio
    odds_ratio = (g1_yes / g1_no) / (g2_yes / g2_no)
    
    # Standard error
    se_log_or = np.sqrt(1/g1_yes + 1/g1_no + 1/g2_yes + 1/g2_no)
    
    # 95% CI
    z = 1.96
    log_or = np.log(odds_ratio)
    ci_lower = np.exp(log_or - z * se_log_or)
    ci_upper = np.exp(log_or + z * se_log_or)
    
    # Interpretation
    if ci_lower > 1.0:
        interpretation = f"⚠️ BIAS DETECTED: {ethnicity_1} significantly more likely to receive {outcome_col}"
        bias_flag = True
    elif ci_upper < 1.0:
        interpretation = f"⚠️ BIAS DETECTED: {ethnicity_2} significantly more likely to receive {outcome_col}"
        bias_flag = True
    else:
        interpretation = f"✓ No statistically significant bias detected"
        bias_flag = False
    
    return {
        'odds_ratio': odds_ratio,
        'ci_lower': ci_lower,
        'ci_upper': ci_upper,
        'group1': ethnicity_1,
        'group2': ethnicity_2,
        'group1_yes': int(g1_yes),
        'group1_no': int(g1_no),
        'group2_yes': int(g2_yes),
        'group2_no': int(g2_no),
        'interpretation': interpretation,
        'bias_detected': bias_flag
    }

# ==============================================================================
# AI RECOMMENDATION (Simplified - no OpenAI call for demo)
# ==============================================================================

def generate_recommendation(
    similar_cases: pd.DataFrame,
    bias_analysis: Dict,
    new_case_ethnicity: str
) -> str:
    """Generate recommendation based on similar cases and bias analysis"""
    
    n_similar = len(similar_cases)
    
    # Analyze third striker rate
    if 'Third Striker' in similar_cases.columns:
        third_striker_rate = (similar_cases['Third Striker'] == 'YES').sum() / n_similar
    else:
        third_striker_rate = 0
    
    # Sentence statistics
    if 'aggregate sentence in months' in similar_cases.columns:
        sentences = similar_cases['aggregate sentence in months'].dropna()
        avg_sentence = sentences.mean() if len(sentences) > 0 else 0
        median_sentence = sentences.median() if len(sentences) > 0 else 0
    else:
        avg_sentence = 0
        median_sentence = 0
    
    # Build recommendation
    recommendation = f"""
## RECOMMENDATION REPORT

### Similar Cases Found
Found **{n_similar} similar cases** in the database with average similarity score of {similar_cases['similarity'].mean():.2f}

### Historical Charging Patterns
- **Third Striker Enhancement**: {third_striker_rate:.1%} of similar cases
- **Average Sentence**: {avg_sentence:.0f} months ({avg_sentence/12:.1f} years)
- **Median Sentence**: {median_sentence:.0f} months ({median_sentence/12:.1f} years)

### Bias Analysis
{bias_analysis.get('interpretation', 'No bias analysis available')}

**Statistical Details:**
- Odds Ratio: {bias_analysis.get('odds_ratio', 'N/A'):.2f}
- 95% CI: [{bias_analysis.get('ci_lower', 0):.2f}, {bias_analysis.get('ci_upper', 0):.2f}]
- Group Sizes: {bias_analysis.get('group1', 'N/A')} (n={bias_analysis.get('group1_yes', 0) + bias_analysis.get('group1_no', 0)}), {bias_analysis.get('group2', 'N/A')} (n={bias_analysis.get('group2_yes', 0) + bias_analysis.get('group2_no', 0)})

### Recommended Action
Based on historical patterns:
"""
    
    if third_striker_rate > 0.7:
        recommendation += f"\n- **Third Strike enhancement** was applied in {third_striker_rate:.1%} of similar cases"
    elif third_striker_rate > 0.3:
        recommendation += f"\n- Third Strike enhancement applied in {third_striker_rate:.1%} of similar cases - **discretionary**"
    else:
        recommendation += f"\n- Third Strike enhancement **rarely applied** ({third_striker_rate:.1%}) in similar cases"
    
    if bias_analysis.get('bias_detected'):
        recommendation += f"\n\n⚠️ **CAUTION**: Statistical analysis indicates potential racial bias in historical charging patterns. Consider whether third strike is warranted independent of historical precedent."
    
    recommendation += f"\n\n### Case Citations for Review\n"
    for idx, row in similar_cases.head(5).iterrows():
        recommendation += f"- **{row.get('cdcno', 'Unknown')}**: {row.get('controlling offense', 'N/A')}, Similarity: {row.get('similarity', 0):.2f}\n"
    
    return recommendation

# ==============================================================================
# STREAMLIT APP
# ==============================================================================

def main():
    st.set_page_config(
        page_title="Attorney Recommendation System - Demo",
        page_icon="⚖️",
        layout="wide"
    )
    
    st.title("⚖️ Attorney Recommendation System")
    st.markdown("**Demo MVP** - Similar Case Retrieval + Bias Detection + AI Recommendation")
    
    # Sidebar
    with st.sidebar:
        st.header("Configuration")
        data_source = st.selectbox(
            "Data Source",
            ["Default (95k records)", "NNN Data"],
            index=0
        )
        
        st.markdown("---")
        st.markdown("### About This Demo")
        st.markdown("""
        This system:
        1. Finds similar historical cases
        2. Detects racial bias patterns
        3. Provides evidence-based recommendations
        
        **Note**: This is a proof-of-concept demo.
        """)
    
    # Initialize session state
    if 'data_loaded' not in st.session_state:
        st.session_state.data_loaded = False
    
    # Load data
    if not st.session_state.data_loaded:
        with st.spinner("Loading 95,000+ historical cases..."):
            try:
                # Load data
                demographics_df, current_df, prior_df = load_data_from_urls(
                    DEFAULT_DATA_URL,
                    CURRENT_COMMITMENTS_URL,
                    PRIOR_COMMITMENTS_URL
                )
                
                # Precompute prior counts (fast group-by instead of per-row lookup)
                st.info("Computing features for all cases...")
                prior_counts = prior_df.groupby('cdcno').size().to_dict()

                extractor = SimpleFeatureExtractor()
                demographics_df['features'] = demographics_df.apply(
                    lambda row: extractor.extract(row, prior_counts),
                    axis=1
                )
                demographics_df['feature_vector'] = demographics_df['features'].apply(
                    lambda f: f.to_array()
                )
                
                st.session_state.demographics_df = demographics_df
                st.session_state.current_df = current_df
                st.session_state.prior_df = prior_df
                st.session_state.extractor = extractor
                st.session_state.data_loaded = True
                
                st.success(f"✓ Loaded {len(demographics_df):,} cases successfully!")
                
            except Exception as e:
                st.error(f"Error loading data: {str(e)}")
                return
    
    # Main content
    st.header("Enter New Case for Evaluation")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        offense_description = st.text_input(
            "Controlling Offense",
            placeholder="e.g., ROBBERY - FIRST DEGREE"
        )
        
        offense_table = st.selectbox(
            "Offense Table",
            options=['A', 'B', 'C', 'D', 'E', 'F'],
            index=1,
            help="A = Most serious (murder), F = Least serious"
        )
        
    with col2:
        ethnicity = st.selectbox(
            "Defendant Ethnicity",
            options=['Black', 'White', 'Hispanic', 'Asian', 'Other'],
            index=0
        )
        
        age = st.number_input(
            "Age at Offense",
            min_value=18,
            max_value=80,
            value=28
        )
    
    with col3:
        county = st.selectbox(
            "County",
            options=['Los Angeles', 'San Diego', 'Orange', 'Riverside', 'San Bernardino', 'Other'],
            index=0
        )
        
        top_k = st.slider(
            "Number of similar cases to retrieve",
            min_value=5,
            max_value=20,
            value=10
        )
    
    # Search button
    if st.button("🔍 Find Similar Cases & Analyze", type="primary"):
        if not offense_description:
            st.warning("Please enter an offense description")
            return
        
        # Create new case
        new_case = pd.Series({
            'controlling offense': offense_description,
            'Table': offense_table,
            'ethnicity': ethnicity,
            'age_at_offense': age,
            'controlling case sentencing county': county,
            'aggregate sentence in months': 0  # Unknown for new case
        })
        
        # Extract features
        with st.spinner("Extracting case features..."):
            prior_counts = st.session_state.prior_df.groupby('cdcno').size().to_dict()
            new_features = st.session_state.extractor.extract(
                new_case,
                prior_counts
            )
        
        # Find similar cases
        with st.spinner(f"Searching {len(st.session_state.demographics_df):,} cases..."):
            similar_cases = find_similar_cases(
                new_features,
                st.session_state.demographics_df,
                top_k=top_k,
                county_filter=county if county != 'Other' else None
            )
        
        if len(similar_cases) == 0:
            st.warning("No similar cases found. Try removing county filter.")
            return
        
        # Display similar cases
        st.header("📊 Similar Cases Found")
        
        display_cols = [
            'cdcno', 'controlling offense', 'Table', 'ethnicity',
            'age_at_offense', 'aggregate sentence in months',
            'Third Striker', 'similarity'
        ]
        display_cols = [c for c in display_cols if c in similar_cases.columns]
        
        st.dataframe(
            similar_cases[display_cols].head(top_k),
            use_container_width=True,
            hide_index=True
        )
        
        # Bias detection
        st.header("⚖️ Bias Analysis")
        
        # Get most common other ethnicity for comparison
        ethnicity_counts = similar_cases['ethnicity'].value_counts()
        
        if ethnicity in ethnicity_counts.index and len(ethnicity_counts) > 1:
            other_ethnicities = ethnicity_counts.drop(ethnicity)
            comparison_ethnicity = other_ethnicities.index[0]
        elif len(ethnicity_counts) > 1:
            comparison_ethnicity = ethnicity_counts.index[1]
        else:
            st.warning("Insufficient ethnic diversity for bias analysis")
            comparison_ethnicity = None
        
        if comparison_ethnicity:
            with st.spinner("Computing odds ratios..."):
                bias_analysis = compute_odds_ratio(
                    similar_cases,
                    ethnicity,
                    comparison_ethnicity,
                    outcome_col='Third Striker'
                )
            
            # Display bias analysis
            if 'error' in bias_analysis:
                st.warning(bias_analysis['error'])
            else:
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric(
                        "Odds Ratio",
                        f"{bias_analysis['odds_ratio']:.2f}",
                        help="OR > 1.5 or < 0.67 suggests potential bias"
                    )
                
                with col2:
                    st.metric(
                        "95% CI Lower",
                        f"{bias_analysis['ci_lower']:.2f}"
                    )
                
                with col3:
                    st.metric(
                        "95% CI Upper",
                        f"{bias_analysis['ci_upper']:.2f}"
                    )
                
                # Interpretation
                if bias_analysis['bias_detected']:
                    st.error(bias_analysis['interpretation'])
                else:
                    st.success(bias_analysis['interpretation'])
                
                # Contingency table
                st.subheader("Statistical Details")
                contingency_df = pd.DataFrame({
                    'Group': [bias_analysis['group1'], bias_analysis['group2']],
                    'Third Striker = YES': [bias_analysis['group1_yes'], bias_analysis['group2_yes']],
                    'Third Striker = NO': [bias_analysis['group1_no'], bias_analysis['group2_no']]
                })
                st.dataframe(contingency_df, hide_index=True)
        else:
            bias_analysis = {'interpretation': 'Insufficient diversity for bias analysis'}
        
        # Generate recommendation
        st.header("💡 AI-Generated Recommendation")
        
        with st.spinner("Generating recommendation..."):
            recommendation = generate_recommendation(
                similar_cases,
                bias_analysis,
                ethnicity
            )
        
        st.markdown(recommendation)
        
        # Export option
        st.divider()
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Download similar cases
            csv = similar_cases[display_cols].to_csv(index=False)
            st.download_button(
                "📥 Download Similar Cases (CSV)",
                csv,
                "similar_cases.csv",
                "text/csv"
            )
        
        with col2:
            # Download full report
            full_report = f"""# Attorney Recommendation Report

## New Case Summary
- Offense: {offense_description}
- Table: {offense_table}
- Ethnicity: {ethnicity}
- Age: {age}
- County: {county}

{recommendation}
"""
            st.download_button(
                "📄 Download Full Report (MD)",
                full_report,
                "recommendation_report.md",
                "text/markdown"
            )

if __name__ == "__main__":
    main()
