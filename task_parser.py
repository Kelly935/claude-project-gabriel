"""
Task Parser Module for Autonomous GAIA Agent

This module extracts structured information from raw natural language task descriptions.
It identifies task type, required actions, constraints, and expected output format.
"""

import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum


class TaskType(Enum):
    """Classification of task types based on primary operation required"""
    CODING = "coding"              # Requires writing/executing code
    RESEARCH = "research"          # Requires information lookup
    CALCULATION = "calculation"    # Mathematical/logical computation
    MULTI_STEP = "multi_step"      # Complex task requiring multiple operations
    DATA_PROCESSING = "data_processing"  # Transform/analyze data


@dataclass
class ParsedTask:
    """Structured representation of a parsed task"""
    raw_text: str
    task_type: TaskType
    primary_action: str           # Main verb/action required
    entities: Dict[str, Any]      # Extracted entities (numbers, names, lists, etc.)
    constraints: List[str]        # Requirements/conditions to satisfy
    expected_output_type: str     # Expected type of answer (list, int, string, etc.)
    complexity: int               # 1-5 scale of task complexity
    requires_tools: List[str]     # External tools needed (web_search, python_exec, etc.)


class TaskParser:
    """
    Parses raw GAIA task descriptions into structured format.
    
    Key Design Decisions:
    1. Pattern-based extraction for reliability
    2. Multiple heuristics to handle ambiguity
    3. Conservative classification (prefer MULTI_STEP when uncertain)
    4. Explicit entity extraction to avoid downstream errors
    """
    
    def __init__(self):
        # Keywords that indicate task type
        # Reasoning: These patterns appear frequently in GAIA benchmark tasks
        self.coding_keywords = [
            r'\bwrite\s+(?:a\s+)?(?:python\s+)?function\b',
            r'\bimplement\b',
            r'\bcode\b',
            r'\bprogram\b',
            r'\breturn.*list\b',
            r'\bcreate\s+(?:a\s+)?(?:function|class|script)\b'
        ]
        
        self.research_keywords = [
            r'\bresearch\b',
            r'\bfind\s+(?:out|the)\b',
            r'\bwho\s+is\b',
            r'\bwhat\s+is\b',
            r'\blatest\b',
            r'\bcurrent\b',
            r'\blook\s+up\b',
            r'\bCEO\b',
            r'\bfounder\b'
        ]
        
        self.calculation_keywords = [
            r'\bcalculate\b',
            r'\bcompute\b',
            r'\bsum\b',
            r'\baverage\b',
            r'\bcount\b',
            r'\bsquare\b',
            r'\bmultiply\b'
        ]
    
    def parse(self, raw_task: str) -> ParsedTask:
        """
        Main parsing function - orchestrates all sub-parsers.
        
        Args:
            raw_task: Raw natural language task description
            
        Returns:
            ParsedTask object with structured information
            
        Reasoning:
        - First classify task type (influences how we parse the rest)
        - Then extract entities specific to that task type
        - Finally identify constraints and output format
        """
        # Normalize input
        task_normalized = raw_task.strip()
        
        # Step 1: Classify task type
        task_type = self._classify_task_type(task_normalized)
        
        # Step 2: Extract primary action (main verb)
        primary_action = self._extract_primary_action(task_normalized)
        
        # Step 3: Extract entities based on task type
        entities = self._extract_entities(task_normalized, task_type)
        
        # Step 4: Identify constraints
        constraints = self._extract_constraints(task_normalized)
        
        # Step 5: Determine expected output format
        output_type = self._infer_output_type(task_normalized, entities, constraints)
        
        # Step 6: Assess complexity
        complexity = self._assess_complexity(task_type, constraints, entities)
        
        # Step 7: Identify required tools
        required_tools = self._identify_required_tools(task_type, entities, constraints)
        
        return ParsedTask(
            raw_text=raw_task,
            task_type=task_type,
            primary_action=primary_action,
            entities=entities,
            constraints=constraints,
            expected_output_type=output_type,
            complexity=complexity,
            requires_tools=required_tools
        )
    
    def _classify_task_type(self, task: str) -> TaskType:
        """
        Classify the primary type of task.
        
        Reasoning for classification priority:
        1. CODING - Most specific patterns (function/return statements)
        2. RESEARCH - Requires external information
        3. CALCULATION - Pure computation
        4. MULTI_STEP - Multiple distinct operations needed
        5. DATA_PROCESSING - Transform existing data
        
        Edge cases handled:
        - Task may have multiple types → choose primary based on main deliverable
        - Ambiguous tasks → default to MULTI_STEP for safety
        """
        task_lower = task.lower()
        
        # Check for coding patterns (highest specificity)
        if any(re.search(pattern, task_lower) for pattern in self.coding_keywords):
            # Additional check: if it also requires research, upgrade to MULTI_STEP
            if any(re.search(pattern, task_lower) for pattern in self.research_keywords):
                return TaskType.MULTI_STEP
            return TaskType.CODING
        
        # Check for research patterns
        if any(re.search(pattern, task_lower) for pattern in self.research_keywords):
            return TaskType.RESEARCH
        
        # Check for calculation patterns
        if any(re.search(pattern, task_lower) for pattern in self.calculation_keywords):
            return TaskType.CALCULATION
        
        # Check for data processing indicators
        if re.search(r'\bgiven\s+(?:a\s+)?list\b', task_lower):
            if re.search(r'\breturn.*(?:new\s+)?list\b', task_lower):
                return TaskType.DATA_PROCESSING
        
        # Default: assume multi-step to be conservative
        return TaskType.MULTI_STEP
    
    def _extract_primary_action(self, task: str) -> str:
        """
        Extract the main action verb from the task.
        
        Reasoning: The primary action helps the reasoning engine
        select the appropriate strategy (write, calculate, lookup, etc.)
        """
        # Common action verbs in GAIA tasks
        action_patterns = [
            r'\b(write|create|implement|build|develop)\b',
            r'\b(calculate|compute|determine|find)\b',
            r'\b(research|lookup|search|identify)\b',
            r'\b(return|output|produce|generate)\b',
            r'\b(sort|filter|transform|reverse|capitalize)\b'
        ]
        
        task_lower = task.lower()
        for pattern in action_patterns:
            match = re.search(pattern, task_lower)
            if match:
                return match.group(1)
        
        # Fallback: extract first verb-like word
        words = task_lower.split()
        for word in words:
            if word.endswith(('e', 'te', 'fy', 'ize', 'ise')):
                return word
        
        return "process"  # Generic fallback
    
    def _extract_entities(self, task: str, task_type: TaskType) -> Dict[str, Any]:
        """
        Extract relevant entities based on task type.
        
        Reasoning: Different task types need different entities:
        - CODING: function params, data types, examples
        - RESEARCH: search terms, entities to lookup
        - CALCULATION: numbers, operators
        - DATA_PROCESSING: input data, transformations
        
        Edge cases:
        - Numbers in examples vs. actual parameters
        - Lists embedded in text vs. descriptions of lists
        """
        entities = {}
        
        # Extract numbers (integers and floats)
        # Reasoning: Most tasks involve numeric parameters or examples
        numbers = [int(n) if n.isdigit() else float(n) 
                  for n in re.findall(r'\b\d+\.?\d*\b', task)]
        if numbers:
            entities['numbers'] = numbers
        
        # Extract list notation [1, 2, 3]
        # Reasoning: Explicit lists often represent input examples
        list_match = re.search(r'\[([^\]]+)\]', task)
        if list_match:
            try:
                # Attempt to parse as Python literal
                import ast
                entities['example_list'] = ast.literal_eval('[' + list_match.group(1) + ']')
            except:
                # If parsing fails, store as raw string
                entities['example_list_raw'] = list_match.group(1)
        
        # Extract data types mentioned
        # Reasoning: Helps validate output format
        type_pattern = r'\b(integer|string|list|dict|tuple|float|boolean|int|str)\b'
        data_types = re.findall(type_pattern, task.lower())
        if data_types:
            entities['mentioned_types'] = list(set(data_types))
        
        # Extract quoted strings (often examples or search terms)
        quoted_strings = re.findall(r'["\']([^"\']+)["\']', task)
        if quoted_strings:
            entities['quoted_text'] = quoted_strings
        
        # For research tasks, extract proper nouns (capitalized words)
        if task_type == TaskType.RESEARCH:
            # Reasoning: Names, companies, places are often capitalized
            proper_nouns = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', task)
            if proper_nouns:
                entities['proper_nouns'] = proper_nouns
        
        return entities
    
    def _extract_constraints(self, task: str) -> List[str]:
        """
        Identify constraints and conditions in the task.
        
        Reasoning: Constraints are critical for validation.
        Missing a constraint leads to incorrect output even if logic is sound.
        
        Common constraint patterns:
        - "only the even numbers"
        - "sorted alphabetically"
        - "in one sentence"
        - "capitalized"
        """
        constraints = []
        task_lower = task.lower()
        
        # Detect "only" constraints (filtering)
        only_matches = re.findall(r'only\s+(?:the\s+)?([^,\.]+)', task_lower)
        for match in only_matches:
            constraints.append(f"filter: {match.strip()}")
        
        # Detect ordering constraints
        if re.search(r'\bsorted?\b', task_lower):
            sort_desc = re.search(r'sorted?\s+([a-z]+)', task_lower)
            if sort_desc:
                constraints.append(f"sort: {sort_desc.group(1)}")
            else:
                constraints.append("sort: ascending")
        
        # Detect transformation constraints
        transforms = [
            (r'\breversed?\b', 'reverse'),
            (r'\bcapitalized?\b', 'capitalize'),
            (r'\blowercase\b', 'lowercase'),
            (r'\buppercase\b', 'uppercase'),
            (r'\bunique\b', 'unique'),
            (r'\bsquared?\b', 'square')
        ]
        
        for pattern, transform_name in transforms:
            if re.search(pattern, task_lower):
                constraints.append(f"transform: {transform_name}")
        
        # Detect format constraints
        if re.search(r'in\s+one\s+sentence', task_lower):
            constraints.append("format: single_sentence")
        
        if re.search(r'summarize', task_lower):
            constraints.append("format: summary")
        
        return constraints
    
    def _infer_output_type(self, task: str, entities: Dict, constraints: List[str]) -> str:
        """
        Infer the expected output data type.
        
        Reasoning: Validation module needs this to check type correctness.
        
        Priority:
        1. Explicit type mentioned ("return a list")
        2. Implied by constraints ("sorted" → list)
        3. Inferred from entities (example list → list output)
        4. Default based on task type
        """
        task_lower = task.lower()
        
        # Check for explicit return type
        return_match = re.search(r'return(?:s)?\s+(?:a\s+)?(\w+)', task_lower)
        if return_match:
            return_type = return_match.group(1)
            if return_type in ['list', 'dict', 'string', 'integer', 'float', 'boolean']:
                return return_type
        
        # Infer from constraints
        for constraint in constraints:
            if 'sort' in constraint or 'filter' in constraint:
                return 'list'
        
        # Infer from entities
        if 'example_list' in entities:
            return 'list'
        
        if 'numbers' in entities and len(entities['numbers']) > 1:
            return 'list'
        
        # Check for summary/sentence output
        if re.search(r'summarize|sentence', task_lower):
            return 'string'
        
        # Default
        return 'unknown'
    
    def _assess_complexity(self, task_type: TaskType, constraints: List[str], 
                          entities: Dict) -> int:
        """
        Assess task complexity on a 1-5 scale.
        
        Reasoning: Helps reasoning engine decide between simple/complex strategies.
        
        Factors:
        - Number of constraints (more = harder)
        - Task type (MULTI_STEP inherently complex)
        - Number of operations required
        - Presence of edge cases
        """
        complexity = 1
        
        # Base complexity by type
        type_complexity = {
            TaskType.CALCULATION: 1,
            TaskType.RESEARCH: 2,
            TaskType.CODING: 3,
            TaskType.DATA_PROCESSING: 3,
            TaskType.MULTI_STEP: 4
        }
        complexity = type_complexity.get(task_type, 2)
        
        # Add complexity for each constraint
        complexity += min(len(constraints), 2)
        
        # Cap at 5
        return min(complexity, 5)
    
    def _identify_required_tools(self, task_type: TaskType, entities: Dict,
                                constraints: List[str]) -> List[str]:
        """
        Identify what external tools/capabilities are needed.
        
        Reasoning: Execution module needs to know what tools to prepare.
        
        Tool categories:
        - python_exec: Code execution
        - web_search: Internet research
        - web_scrape: Extract web content
        - calculator: Math operations
        - file_io: Read/write files
        """
        tools = []
        
        # Map task types to primary tools
        if task_type in [TaskType.CODING, TaskType.DATA_PROCESSING]:
            tools.append('python_exec')
        
        if task_type == TaskType.RESEARCH:
            tools.append('web_search')
        
        if task_type == TaskType.CALCULATION:
            tools.append('calculator')
        
        if task_type == TaskType.MULTI_STEP:
            # May need multiple tools
            tools.extend(['python_exec', 'web_search'])
        
        # Add specific tools based on constraints
        if any('transform' in c for c in constraints):
            tools.append('python_exec')
        
        return list(set(tools))  # Remove duplicates


# Edge case handling examples:
# 
# Edge Case 1: Ambiguous filtering
# Task: "Return squares of even numbers from [1,2,3,4]"
# Risk: Might square ALL then filter, or filter THEN square
# Solution: Parser identifies "only even" constraint, reasoning engine
#          must decide order of operations
#
# Edge Case 2: Multiple transformations
# Task: "Reverse words, sort alphabetically, capitalize"
# Risk: Order of operations affects output
# Solution: Parser extracts ALL constraints, reasoning engine must
#          determine correct sequence
#
# Edge Case 3: Type confusion
# Task: "Return a list of integers" with example [1.5, 2.7]
# Risk: Example conflicts with stated type
# Solution: Parser captures both, validation module flags conflict


def parse_task(raw_task: str) -> ParsedTask:
    """Convenience function for parsing a single task"""
    parser = TaskParser()
    return parser.parse(raw_task)


if __name__ == "__main__":
    # Test with sample tasks
    test_tasks = [
        "Write a Python function that takes a list of integers and returns a list of the squares of only the even numbers.",
        "Research the latest CEO of OpenAI and summarize in one sentence.",
        "Given a list of words, return a new list with words reversed, sorted alphabetically, and capitalized."
    ]
    
    parser = TaskParser()
    for i, task in enumerate(test_tasks, 1):
        print(f"\n{'='*60}")
        print(f"Task {i}: {task}")
        print('='*60)
        parsed = parser.parse(task)
        print(f"Type: {parsed.task_type.value}")
        print(f"Action: {parsed.primary_action}")
        print(f"Entities: {parsed.entities}")
        print(f"Constraints: {parsed.constraints}")
        print(f"Output Type: {parsed.expected_output_type}")
        print(f"Complexity: {parsed.complexity}/5")
        print(f"Tools: {parsed.requires_tools}")
