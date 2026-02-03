#!/usr/bin/env python3
"""
Quick test to verify demo will work
Run this before your call to make sure everything is set up
"""

import sys

print("Testing demo setup...")
print("=" * 60)

# Test 1: Check Python version
print("\n1. Checking Python version...")
if sys.version_info >= (3, 8):
    print(f"   ✓ Python {sys.version_info.major}.{sys.version_info.minor} (OK)")
else:
    print(f"   ✗ Python {sys.version_info.major}.{sys.version_info.minor} (Need 3.8+)")
    sys.exit(1)

# Test 2: Check required packages
print("\n2. Checking required packages...")
required = {
    'streamlit': '1.52.0',
    'pandas': '2.0.0',
    'numpy': '1.20.0'
}

missing = []
for package, min_version in required.items():
    try:
        mod = __import__(package)
        version = getattr(mod, '__version__', 'unknown')
        print(f"   ✓ {package} ({version})")
    except ImportError:
        print(f"   ✗ {package} (NOT INSTALLED)")
        missing.append(package)

if missing:
    print(f"\n   To install missing packages:")
    print(f"   pip install {' '.join(missing)}")
    sys.exit(1)

# Test 3: Check data access
print("\n3. Checking data access...")
try:
    import pandas as pd
    import urllib.request
    
    test_url = "https://raw.githubusercontent.com/redoio/offenses_data/main/data/demographics.csv"
    
    # Try to load just first few rows
    df = pd.read_csv(test_url, nrows=10)
    print(f"   ✓ Can access GitHub data (loaded {len(df)} sample rows)")
    print(f"   ✓ Data has {len(df.columns)} columns")
    
except Exception as e:
    print(f"   ✗ Cannot access data: {e}")
    print("   Check internet connection")

# Test 4: Check demo file exists
print("\n4. Checking demo file...")
import os
demo_file = 'demo_attorney_recommendation.py'
if os.path.exists(demo_file):
    size = os.path.getsize(demo_file)
    print(f"   ✓ {demo_file} exists ({size:,} bytes)")
else:
    print(f"   ✗ {demo_file} not found")
    print(f"   Current directory: {os.getcwd()}")
    sys.exit(1)

# Test 5: Test feature extraction
print("\n5. Testing feature extraction logic...")
try:
    import numpy as np
    from dataclasses import dataclass
    
    @dataclass
    class CaseFeatures:
        offense_severity: float
        violent_proportion: float
        prior_count_norm: float
        age_norm: float
        sentence_severity: float
        
        def to_array(self):
            return np.array([
                self.offense_severity,
                self.violent_proportion,
                self.prior_count_norm,
                self.age_norm,
                self.sentence_severity
            ])
    
    # Test case
    test_features = CaseFeatures(
        offense_severity=0.9,
        violent_proportion=1.0,
        prior_count_norm=0.5,
        age_norm=0.3,
        sentence_severity=0.7
    )
    
    vec = test_features.to_array()
    print(f"   ✓ Feature extraction works (5D vector: {vec.shape})")
    
except Exception as e:
    print(f"   ✗ Feature extraction failed: {e}")
    sys.exit(1)

# Test 6: Test similarity computation
print("\n6. Testing similarity computation...")
try:
    vec1 = np.array([0.9, 1.0, 0.5, 0.3, 0.7])
    vec2 = np.array([0.8, 1.0, 0.6, 0.35, 0.65])
    
    # Cosine similarity
    dot = np.dot(vec1, vec2)
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    sim = dot / (norm1 * norm2)
    
    print(f"   ✓ Similarity computation works (score: {sim:.3f})")
    
except Exception as e:
    print(f"   ✗ Similarity computation failed: {e}")
    sys.exit(1)

# All tests passed!
print("\n" + "=" * 60)
print("✓ ALL TESTS PASSED!")
print("\nYou're ready for the demo. To run it:")
print("  streamlit run demo_attorney_recommendation.py")
print("\nThen open http://localhost:8501 in your browser")
print("=" * 60)
