# Autonomous GAIA Agent

A modular, autonomous agent designed to process GAIA (General AI Assistants) benchmark tasks with explicit reasoning, execution, and validation.

## Architecture Overview

The agent consists of four core modules working in a pipeline:

```
Raw Task Input
    ↓
┌─────────────────┐
│  Task Parser    │  Extracts structured information
└────────┬────────┘
         ↓
┌─────────────────┐
│ Reasoning Engine│  Generates execution plan with logic checks
└────────┬────────┘
         ↓
┌─────────────────┐
│Execution Module │  Executes planned steps
└────────┬────────┘
         ↓
┌─────────────────┐
│Validation Module│  Verifies correctness
└────────┬────────┘
         ↓
  Validated Output
```

## Module Descriptions

### 1. Task Parser (`task_parser.py`)
Converts natural language task descriptions into structured format.

**Key Features:**
- Task type classification (coding, research, calculation, multi-step)
- Entity extraction (numbers, lists, data types)
- Constraint identification (filters, transformations, format requirements)
- Output type inference

**Example:**
```python
from task_parser import parse_task

task = parse_task("Return squares of only even numbers from a list")
print(task.task_type)      # TaskType.CODING
print(task.constraints)    # ['filter: even numbers', 'transform: square']
print(task.expected_output_type)  # 'list'
```

### 2. Reasoning Engine (`reasoning_engine.py`)
Generates step-by-step execution plans with dependency management and validation.

**Key Features:**
- Task-specific planning strategies
- Explicit operation sequencing (critical for correctness)
- Dependency validation (no circular dependencies)
- Data flow validation (all inputs available when needed)
- Confidence scoring
- Risk identification

**Example:**
```python
from reasoning_engine import generate_execution_plan

plan = generate_execution_plan(parsed_task)
for step in plan.steps:
    print(f"{step.step_id}: {step.description}")
    print(f"  Depends on: {step.depends_on}")
    print(f"  Validation: {step.validation_checks}")
```

### 3. Execution Module (`execution_module.py`)
Executes planned steps in a sandboxed environment with error handling.

**Key Features:**
- Safe code execution (restricted builtins)
- Step-by-step execution with logging
- Error capture and reporting
- Fallback strategy support

**Example:**
```python
from execution_module import ExecutionModule

executor = ExecutionModule()
success, output, context = executor.execute_plan(plan)
print(f"Success: {success}")
print(f"Output: {output}")
```

### 4. Validation Module (`validation_module.py`)
Multi-layer validation of outputs against task requirements.

**Validation Layers:**
1. **Type Validation**: Correct data type
2. **Format Validation**: Matches expected structure
3. **Constraint Validation**: All requirements satisfied
4. **Logic Validation**: Output makes sense
5. **Completeness Validation**: Nothing missing

**Example:**
```python
from validation_module import validate_output

report = validate_output(output, parsed_task, context)
print(report.summary)
for issue in report.issues:
    print(f"{issue.severity}: {issue.message}")
    print(f"  → {issue.suggestion}")
```

## Complete Workflow

### Using the Autonomous Agent

```python
from autonomous_agent import AutonomousAgent

agent = AutonomousAgent()

# Process a task
result = agent.process_task(
    "Write a function that returns squares of only even numbers",
    expected_output=[4, 16]  # Optional, for validation
)

print(f"Success: {result.success}")
print(f"Output: {result.output}")
print(f"Confidence: {result.confidence}")
```

## Key Design Decisions

### 1. **Explicit Operation Sequencing**
**Problem**: Tasks like "squares of only even numbers" can be misinterpreted.
- ❌ Wrong: Square all → filter
- ✅ Right: Filter even → square

**Solution**: Reasoning engine explicitly determines operation order based on dependencies.

### 2. **Scope Identification (Element vs Collection)**
**Problem**: "Reverse words" could mean reverse each word OR reverse the list.
- ❌ Wrong: `['apple', 'banana']` → `['banana', 'apple']` (list reversed)
- ✅ Right: `['apple', 'banana']` → `['elppa', 'ananab']` (words reversed)

**Solution**: Parser and reasoning engine distinguish element-wise from collection-level operations.

### 3. **Multi-Layer Validation**
**Problem**: Type-correct output can still be logically wrong.
- Output: `[1, 4, 9, 16]` (type: list ✓)
- Expected: `[4, 16]` (values: ✗)

**Solution**: Validation checks types, formats, AND constraint satisfaction.

## Running Tests

### Test Individual Modules
```bash
# Test parser
python task_parser.py

# Test reasoning engine
python reasoning_engine.py

# Test execution module
python execution_module.py

# Test validation module
python validation_module.py
```

### Run Complete Workflow
```bash
python autonomous_agent.py
```

## Debugging Failed Tasks

See `task_debugging_analysis.md` for detailed analysis of common failure patterns and fixes.

### Example: Debugging a Failed Task
```python
from validation_module import ValidationModule

validator = ValidationModule()

# Debug a failed task
debug_report = validator.debug_task_failure(
    task=parsed_task,
    agent_output=[1, 4, 9, 16],
    expected_output=[4, 16],
    error=None,
    suspected_module="reasoning engine"
)

print(debug_report['root_cause'])
for diagnosis in debug_report['diagnosis']:
    print(f"  - {diagnosis}")
for fix in debug_report['recommendations']:
    print(f"  → {fix}")
```

## Common Issues and Solutions

### Issue 1: Wrong Operation Order
**Symptom**: Output has wrong values but correct type  
**Example**: `[1, 4, 9, 16]` instead of `[4, 16]`  
**Root Cause**: Transformation applied before filtering  
**Fix**: Update reasoning engine to sequence filters before transformations

### Issue 2: Type Errors
**Symptom**: `TypeError: 'int' object is not iterable`  
**Root Cause**: Element-wise operation applied to collection or vice versa  
**Fix**: Add scope detection in parser, validate data types in executor

### Issue 3: Missing Constraints
**Symptom**: Correct logic but incomplete output  
**Root Cause**: Parser missed a constraint  
**Fix**: Enhance constraint extraction patterns in parser

## Optimization Opportunities

1. **Caching**: Store successful plans for similar tasks
2. **Parallel Execution**: Run independent steps concurrently
3. **Learning**: Track which strategies work best for each task type
4. **Progressive Refinement**: Start simple, add complexity only if needed
5. **Confidence-Based Retry**: Low confidence triggers alternative approaches

## File Structure

```
.
├── README.md                       # This file
├── agent_architecture.md           # Architecture design document
├── task_parser.py                  # Module 1: Task parsing
├── reasoning_engine.py             # Module 2: Execution planning
├── execution_module.py             # Module 3: Step execution
├── validation_module.py            # Module 4: Output validation
├── autonomous_agent.py             # Main agent orchestrator
└── task_debugging_analysis.md     # Debugging guide
```

## Example Tasks

### Task 1: Simple Coding
```
Task: Write a Python function that takes a list of integers and 
      returns a list of the squares of only the even numbers.
Input: [1, 2, 3, 4]
Output: [4, 16]
```

### Task 2: Data Processing
```
Task: Given a list of words, return a new list with words reversed, 
      sorted alphabetically, and capitalized.
Input: ['apple', 'banana', 'orange']
Output: ['Ananab', 'Egnaro', 'Elppa']
```

### Task 3: Research
```
Task: Research the latest CEO of OpenAI and summarize in one sentence.
Output: "Sam Altman is the CEO of OpenAI."
```

## Next Steps

1. **Implement Fixes**: Apply recommendations from debugging analysis
2. **Expand Test Suite**: Add more edge cases
3. **Add Real Tool Integration**: Connect to actual web search APIs
4. **Enhance Code Generation**: Use AST manipulation for more reliable code
5. **Add Learning Component**: Track and learn from successful strategies

## Contributing

When adding new features:
1. Maintain module separation (each module has clear responsibility)
2. Add validation checks at each step
3. Include detailed comments explaining reasoning
4. Add test cases for new task types
5. Update documentation

## License

MIT License - See LICENSE file for details
