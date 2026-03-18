"""
Autonomous GAIA Agent - Complete Workflow

This is the main agent that orchestrates all modules to process GAIA tasks
from raw input to validated output.
"""

from typing import Any, Dict, Optional
from dataclasses import dataclass

from task_parser import TaskParser, ParsedTask
from reasoning_engine import ReasoningEngine, ExecutionPlan
from execution_module import ExecutionModule, ExecutionContext
from validation_module import ValidationModule, ValidationReport


@dataclass
class AgentResult:
    """Complete result from agent processing"""
    task_text: str
    parsed_task: ParsedTask
    execution_plan: ExecutionPlan
    output: Any
    validation: ValidationReport
    success: bool
    execution_log: list
    total_steps: int
    confidence: float


class AutonomousAgent:
    """
    Complete autonomous agent for GAIA tasks.
    
    Pipeline:
    1. Parse raw task → structured task
    2. Generate execution plan → step-by-step strategy
    3. Execute plan → produce output
    4. Validate output → verify correctness
    5. Return result or retry if failed
    """
    
    def __init__(self, max_retries: int = 2):
        self.parser = TaskParser()
        self.reasoning_engine = ReasoningEngine()
        self.executor = ExecutionModule()
        self.validator = ValidationModule()
        self.max_retries = max_retries
    
    def process_task(self, task_text: str, 
                     expected_output: Optional[Any] = None) -> AgentResult:
        """
        Process a GAIA task end-to-end.
        
        Args:
            task_text: Raw task description
            expected_output: Optional expected output for validation
            
        Returns:
            AgentResult with all processing details
        """
        print(f"\n{'='*70}")
        print(f"PROCESSING TASK")
        print(f"{'='*70}")
        print(f"Task: {task_text}")
        print(f"{'='*70}\n")
        
        # Step 1: Parse task
        print("Step 1: Parsing task...")
        parsed_task = self.parser.parse(task_text)
        print(f"  Task Type: {parsed_task.task_type.value}")
        print(f"  Primary Action: {parsed_task.primary_action}")
        print(f"  Constraints: {parsed_task.constraints}")
        print(f"  Expected Output Type: {parsed_task.expected_output_type}")
        print(f"  Complexity: {parsed_task.complexity}/5")
        
        # Step 2: Generate execution plan
        print("\nStep 2: Generating execution plan...")
        plan = self.reasoning_engine.generate_plan(parsed_task)
        print(f"  Generated {len(plan.steps)} steps")
        print(f"  Plan Confidence: {plan.confidence:.2f}")
        print(f"  Total Complexity: {plan.total_complexity}")
        if plan.potential_issues:
            print(f"  ⚠ Potential Issues:")
            for issue in plan.potential_issues:
                print(f"    - {issue}")
        
        print("\n  Execution Steps:")
        for step in plan.steps:
            print(f"    {step.step_id}. {step.description}")
        
        # Step 3: Execute plan
        print("\nStep 3: Executing plan...")
        success, output, context = self.executor.execute_plan(plan)
        
        if success:
            print(f"  ✓ Execution succeeded")
            print(f"  Output: {output}")
        else:
            print(f"  ✗ Execution failed")
            print(f"  Check execution log for details")
        
        # Step 4: Validate output
        print("\nStep 4: Validating output...")
        validation = self.validator.validate(output, parsed_task, context)
        print(f"  {validation.summary}")
        print(f"  Validation Score: {validation.score:.2f}")
        
        if validation.issues:
            print(f"\n  Validation Issues:")
            for issue in validation.issues:
                print(f"    [{issue.severity.upper()}] {issue.message}")
                print(f"      → {issue.suggestion}")
        
        # Step 5: Compare with expected if provided
        if expected_output is not None:
            print("\nStep 5: Comparing with expected output...")
            if output == expected_output:
                print(f"  ✓ Output matches expected!")
            else:
                print(f"  ✗ Output does NOT match expected")
                print(f"    Expected: {expected_output}")
                print(f"    Actual:   {output}")
        
        # Create result
        result = AgentResult(
            task_text=task_text,
            parsed_task=parsed_task,
            execution_plan=plan,
            output=output,
            validation=validation,
            success=success and validation.is_valid,
            execution_log=context.execution_log,
            total_steps=len(plan.steps),
            confidence=plan.confidence * validation.score
        )
        
        print(f"\n{'='*70}")
        print(f"FINAL RESULT: {'SUCCESS' if result.success else 'FAILED'}")
        print(f"Overall Confidence: {result.confidence:.2f}")
        print(f"{'='*70}\n")
        
        return result


def demo_workflow():
    """Demonstrate complete workflow with example tasks"""
    agent = AutonomousAgent()
    
    # Example 1: Simple coding task
    print("\n" + "="*70)
    print("EXAMPLE 1: Coding Task (Filter + Transform)")
    print("="*70)
    
    task1 = "Write a Python function that takes a list of integers and returns a list of the squares of only the even numbers."
    result1 = agent.process_task(task1, expected_output=[4, 16])
    
    # Example 2: Data processing task
    print("\n" + "="*70)
    print("EXAMPLE 2: Data Processing Task (Multiple Transformations)")
    print("="*70)
    
    task2 = "Given a list of words, return a new list with words reversed, sorted alphabetically, and capitalized."
    result2 = agent.process_task(task2, expected_output=['Ananab', 'Egnaro', 'Elppa'])
    
    # Example 3: Research task
    print("\n" + "="*70)
    print("EXAMPLE 3: Research Task")
    print("="*70)
    
    task3 = "Research the latest CEO of OpenAI and summarize in one sentence."
    result3 = agent.process_task(task3, expected_output="Sam Altman")
    
    # Summary
    print("\n" + "="*70)
    print("WORKFLOW SUMMARY")
    print("="*70)
    print(f"\nTask 1: {'✓ PASSED' if result1.success else '✗ FAILED'} (confidence: {result1.confidence:.2f})")
    print(f"Task 2: {'✓ PASSED' if result2.success else '✗ FAILED'} (confidence: {result2.confidence:.2f})")
    print(f"Task 3: {'✓ PASSED' if result3.success else '✗ FAILED'} (confidence: {result3.confidence:.2f})")


if __name__ == "__main__":
    demo_workflow()
