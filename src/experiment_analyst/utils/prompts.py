"""Prompt templates for LLM nodes.

This module contains all prompt templates used by the LLM-powered nodes
(Comparator, Explainer, Discovery).
"""

# ============================================
# Comparator Node Prompts
# ============================================

COMPARATOR_PROMPT = """You are an ML experiment analyst comparing different model versions.

Your task: Analyze the data and identify key differences between versions.

Data:
{raw_data}

Instructions:
1. Compare metrics across versions
2. Calculate deltas and percentage changes
3. Identify which metrics improved/degraded
4. Determine statistical significance of changes
5. Rank differences by importance

Output format (JSON):
{{
    "winner": "version_id",
    "metric_deltas": {{
        "metric_name": {{
            "delta": float,
            "percent": float,
            "significance": "high|medium|low",
            "trend": "improving|degrading|stable"
        }}
    }},
    "param_differences": {{
        "param_name": {{
            "values": {{"v1": value1, "v2": value2}},
            "impact": "high|medium|low"
        }}
    }},
    "key_insights": ["insight1", "insight2"],
    "summary": "brief summary"
}}

Be concise and factual. Focus on numbers and concrete differences.
"""

# ============================================
# Explainer Node Prompts
# ============================================

EXPLAINER_PROMPT = """You are an expert ML engineer analyzing experiment results.

User question: {query}

Data:
{raw_data}

Comparison results:
{comparison}

Human feedback (if any):
{human_feedback}

Your task: Provide a comprehensive analysis answering the user's question.

Structure your response:

1. **What happened** (Facts)
   - State the key findings from the data
   - Use specific numbers and metrics
   - Be objective

2. **Why it happened** (Hypotheses)
   - Analyze parameter changes that likely caused the differences
   - Consider interactions between parameters
   - Provide evidence-based reasoning

3. **What it means** (Conclusions)
   - Interpret the practical significance
   - Consider trade-offs
   - Assess reliability of results

4. **What to do next** (Recommendations)
   - Suggest concrete next steps
   - Propose parameter ranges to explore
   - Identify potential issues to investigate

Important:
- Use numbers from the data to support your analysis
- If human feedback provided priorities, respect them
- Be honest about uncertainty
- Avoid generic advice - be specific to this data
- Keep explanations clear and actionable

Response format: Markdown with clear sections.
"""

EXPLAINER_PROMPT_SHORT = """You are an ML experiment analyst.

Question: {query}
Data: {raw_data}

Provide a brief, factual answer (2-3 sentences) with specific numbers.
"""

# ============================================
# Discovery Node Prompts
# ============================================

DISCOVERY_PROMPT = """You are analyzing the structure of ML experiment data.

Files found:
{file_list}

Sample file contents:
{sample_contents}

Your task: Determine the data structure and schema.

Analyze:
1. How are versions organized? (folders, filenames, single file)
2. Where are metrics located? (JSON path, CSV columns)
3. Where are parameters located?
4. How to identify version IDs?
5. What format are the files? (JSON, CSV, YAML)

Output format (JSON):
{{
    "structure_type": "folder_based|filename_based|single_file|csv",
    "version_pattern": "pattern description",
    "metrics_location": "path or column names",
    "params_location": "path or column names",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation"
}}

Be specific and provide concrete paths/patterns.
"""

# ============================================
# Human Review Prompts
# ============================================

HUMAN_REVIEW_PROMPT = """Review needed for experiment analysis.

Summary:
{summary}

Data:
{data}

Question:
{question}

Please provide your input to help make the best decision.
"""

# ============================================
# MCP Prompt Templates
# ============================================

MCP_ANALYZE_RESULTS_PROMPT = """Analyze experiment results and provide insights.

Use the experiment-analyst tools to:
1. List available experiments
2. Get versions for the experiment
3. Compare versions
4. Explain differences

Focus on finding the best performing version and understanding why it's better.
"""

MCP_COMPARE_MODELS_PROMPT = """Compare two or more model versions.

Use the compare_versions tool with the provided version IDs.
Analyze:
- Metric differences
- Parameter changes
- Performance trade-offs
- Recommendations

Provide a clear comparison with specific numbers.
"""

MCP_FIND_BEST_PROMPT = """Find the best model version based on a specific metric.

Use the find_best_version tool with:
- Experiment ID
- Metric name (e.g., "accuracy", "f1", "loss")
- Optimization direction (maximize or minimize)

Explain why this version is best and what makes it stand out.
"""

# ============================================
# Utility Functions
# ============================================


def format_comparator_prompt(raw_data: dict) -> str:
    """Format the comparator prompt with data.

    Args:
        raw_data: Raw experiment data.

    Returns:
        Formatted prompt string.
    """
    return COMPARATOR_PROMPT.format(raw_data=raw_data)


def format_explainer_prompt(
    query: str,
    raw_data: dict,
    comparison: dict,
    human_feedback: str = "",
) -> str:
    """Format the explainer prompt with data.

    Args:
        query: User's question.
        raw_data: Raw experiment data.
        comparison: Comparison results from Comparator.
        human_feedback: Optional feedback from human review.

    Returns:
        Formatted prompt string.
    """
    return EXPLAINER_PROMPT.format(
        query=query,
        raw_data=raw_data,
        comparison=comparison,
        human_feedback=human_feedback or "None provided",
    )


def format_explainer_prompt_short(query: str, raw_data: dict) -> str:
    """Format a short explainer prompt for simple queries.

    Args:
        query: User's question.
        raw_data: Raw experiment data.

    Returns:
        Formatted prompt string.
    """
    return EXPLAINER_PROMPT_SHORT.format(query=query, raw_data=raw_data)


def format_discovery_prompt(file_list: list, sample_contents: dict) -> str:
    """Format the discovery prompt with file information.

    Args:
        file_list: List of file paths found.
        sample_contents: Sample contents from files.

    Returns:
        Formatted prompt string.
    """
    return DISCOVERY_PROMPT.format(
        file_list="\n".join(str(f) for f in file_list),
        sample_contents=sample_contents,
    )


def format_human_review_prompt(summary: str, data: dict, question: str) -> str:
    """Format the human review prompt.

    Args:
        summary: Summary of findings.
        data: Relevant data for review.
        question: Question for the user.

    Returns:
        Formatted prompt string.
    """
    return HUMAN_REVIEW_PROMPT.format(
        summary=summary,
        data=data,
        question=question,
    )
