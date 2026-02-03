# Attorney Recommendation System

A decision-support tool for criminal defense attorneys that retrieves similar historical cases, detects racial bias in charging patterns, and generates evidence-based recommendations. Built as a proof-of-concept MVP using California sentencing data.

## Overview

The system addresses a critical gap in criminal justice: attorneys often lack efficient access to historical case data when evaluating charging decisions. Rather than relying on a fine-tuned language model (which would be opaque, difficult to update, and unable to perform proper statistical analysis), this project uses a hybrid retrieval and statistical analysis approach.

Given a new case, the system:

1. Extracts a 5-dimensional feature vector representing offense severity, violence classification, prior record, age, and sentence length.
2. Searches 95,000+ historical records using cosine similarity to find the most comparable cases.
3. Computes odds ratios with 95% confidence intervals to identify statistically significant racial disparities in charging outcomes.
4. Produces a structured recommendation report citing specific case IDs, historical charging rates, and bias analysis results.

## Architecture

```
New Case Input
      |
      v
Feature Extraction --> 5D vector (severity, violence, priors, age, sentence)
      |
      v
Cosine Similarity Search --> Top-K similar cases from 95K records
      |
      v
Statistical Bias Detection --> Odds ratios + confidence intervals
      |
      v
Recommendation Report --> Charging patterns, bias flags, case citations
```

## Features

- **Similar Case Retrieval**: Finds the most comparable historical cases using a 5-dimensional feature space with cosine similarity scoring.
- **Bias Detection**: Computes odds ratios between demographic groups with 95% confidence intervals using standard epidemiological methods.
- **Recommendation Generation**: Synthesizes retrieval and bias results into a structured report with specific case citations.
- **Data Export**: Download similar cases as CSV or full reports as Markdown.
- **County Filtering**: Narrow results to a specific California county for jurisdictional relevance.

## Data

The system loads three datasets from the [redo.io offenses data repository](https://github.com/redoio/offenses_data):

- **demographics.csv** -- Defendant demographics and case metadata (95,000+ records)
- **current_commitments.csv** -- Current offense and sentencing details
- **prior_commitments.csv** -- Prior criminal history records

Data is loaded at runtime from GitHub-hosted CSV files. An active internet connection is required.

## Requirements

- Python 3.8 or higher
- streamlit
- pandas
- numpy

## Installation

```bash
pip install streamlit pandas numpy
```

## Usage

### Run the Application

```bash
streamlit run main_script.py
```

The application will open in your browser at `http://localhost:8501`. On first launch, it loads and processes all 95,000+ records, which takes roughly one minute.

### Verify Setup

Run the test script before using the application to confirm all dependencies and data access are working:

```bash
python test_demo_setup.py
```

### Example Case Input

Enter the following to test the system:

| Field     | Value                  |
|-----------|------------------------|
| Offense   | ROBBERY - FIRST DEGREE |
| Table     | B                      |
| Ethnicity | Black                  |
| Age       | 28                     |
| County    | Los Angeles            |

The system will return similar cases, a bias analysis between the selected ethnicity and the most common comparison group, and a recommendation report.

## Feature Engineering

Cases are represented as 5-dimensional vectors:

| Dimension          | Description                                        | Normalization         |
|--------------------|----------------------------------------------------|-----------------------|
| Offense Severity   | Based on California Penal Code table (A-F)         | Mapped to 0.0 - 1.0  |
| Violent Proportion | Whether current offense is classified as violent   | Binary (0 or 1)      |
| Prior Count        | Number of prior commitments                        | Log-normalized        |
| Age                | Defendant age at offense                           | Linear, range 18-80  |
| Sentence Severity  | Aggregate sentence length in months                | Log-normalized        |

Similarity between cases is computed using cosine similarity on these vectors.

## Bias Detection Methodology

The system uses odds ratio analysis to detect disparities in third-strike enhancement rates between demographic groups:

1. Among similar cases, counts outcomes (third strike yes/no) for each group.
2. Computes the odds ratio with Haldane-Anscombe continuity correction when cells contain zeros.
3. Calculates a 95% confidence interval using the log-odds standard error.
4. Flags bias when the confidence interval does not include 1.0.

This is the same statistical method used in epidemiological research and has established precedent in legal proceedings.

## Project Structure

```
.
|-- main_script.py              Main Streamlit application
|-- test_demo_setup.py          Setup verification script
|-- EXECUTIVE_SUMMARY.md        Strategic overview and technical roadmap
|-- DEMO_SETUP.md               Detailed setup and demo walkthrough
|-- README_DEMO.md              Demo preparation guide
|-- QUICK_DEMO_REFERENCE.md     Quick reference for live demonstrations
|-- README.md                   This file
```

## Production Roadmap

This MVP demonstrates core feasibility. A production system would add:

- **Semantic embeddings** (e.g., OpenAI text-embedding-3-large) for richer offense description matching
- **PostgreSQL with pgvector** for scalable vector search across 1M+ records
- **Multi-stage retrieval pipeline** combining SQL filtering, feature similarity, and semantic similarity
- **Heckman selection model** for detecting selection bias in addition to outcome bias
- **LLM agent orchestration** with tool-calling for dynamic case analysis
- **Attorney decision tracking** to capture accept/deviate decisions and grow the dataset over time

## Limitations

- Similarity matching uses structured features only; semantic understanding of offense descriptions is not yet implemented.
- Bias detection requires sufficient sample sizes in both comparison groups (minimum 3 per group).
- The recommendation module generates template-based reports rather than LLM-synthesized analysis.
- All data is loaded into memory, which limits scalability beyond the current dataset size.

## License

This project is developed for [redo.io](https://github.com/redoio). See the repository for licensing details.
