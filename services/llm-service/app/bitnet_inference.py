"""
Simple placeholder LLM inference script for Stage 1.

For now, this is a *fake* LLM that just echoes the input in a
BitNet-style message. Later, this file will be replaced or extended
to call the real BitNet model from Microsoft.

The important thing for Stage 1:
- We have a function `run_llm(prompt: str) -> str`
- We have a CLI interface so we can run: python bitnet_inference.py "your text"
"""

import sys


def run_llm(prompt: str) -> str:
    """
    Placeholder BitNet LLM.

    Later we will integrate the real BitNet model here. For now this
    function just formats the prompt in a deterministic way so that
    we can:
      - test the system,
      - write APIs and Dockerfiles around it.
    """
    response = f"[BitNet placeholder] You asked: '{prompt}'. I would normally generate a smart answer here."
    return response


def main():
    if len(sys.argv) != 2:
        print("Usage: python bitnet_inference.py \"<your prompt>\"")
        sys.exit(1)

    prompt = sys.argv[1]
    answer = run_llm(prompt)
    print("LLM response:")
    print(answer)


if __name__ == "__main__":
    main()
