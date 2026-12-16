from mcp.server import MCPServer

mcp = MCPServer("Demo")


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


@mcp.resource("greeting://{name}")
def greeting(name: str) -> str:
    """Greet someone by name."""
    return f"Hello, {name}!"

@mcp.prompt(
    name="review_code",
    description="Generates a structured code review prompt for a given language and snippet."
)
def review_code(code: str, language: str = "Python") -> list:
    return [
        (
            f"Please review the following {language} code for bugs, security issues, "
            f"and readability improvements:\n\n```{language.lower()}\n{code}\n```"
        )
    ]

if __name__ == "__main__":
    mcp.run()