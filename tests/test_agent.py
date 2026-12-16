from types import SimpleNamespace

import pytest

from opsagent import agent


def tool_use(id, name, input=None):
    """En tool_use-blok, som modellen ville sende den."""
    return SimpleNamespace(type="tool_use", id=id, name=name, input=input or {})


def text(t):
    """En text-blok (modellens tanke). run_tools skal ignorere den."""
    return SimpleNamespace(type="text", text=t)


def message(*blocks):
    """Et svar fra modellen med de givne blokke i den givne rækkefølge."""
    return SimpleNamespace(content=list(blocks))

class FakeTools:
    """Registrerer falske værktøjer i agent.TOOL_FUNCTIONS og gemmer de kald, de får."""

    def __init__(self, monkeypatch):
        self._monkeypatch = monkeypatch
        self.calls = []

    def returns(self, name, value):
        """Registrér et værktøj, der returnerer value."""
        def tool(**kwargs):
            self.calls.append((name, kwargs))
            return value
        self._monkeypatch.setitem(agent.TOOL_FUNCTIONS, name, tool)

    def raises(self, name, exception):
        """Registrér et værktøj, der kaster exception."""
        def tool(**kwargs):
            self.calls.append((name, kwargs))
            raise exception
        self._monkeypatch.setitem(agent.TOOL_FUNCTIONS, name, tool)


@pytest.fixture
def fake_tools(monkeypatch):
    """Læg falske værktøjer ind i TOOL_FUNCTIONS. De bliver fjernet igen efter testen.

    Brug: fake_tools.returns("fake_ok", "alt vel"), fake_tools.raises("fake_fail", ValueError("bum")),
    og læs bagefter fake_tools.calls som en liste af (navn, kwargs).
    """
    return FakeTools(monkeypatch)


# --- Tests -----------------------------------------------------------------

def test_only_text_block():
    assert agent.run_tools(message(text("test text"))) == []

cases = [
    pytest.param("string", "string", id="streng sendes som den er"),
    pytest.param(["string","string"],'[\n  "string",\n  "string"\n]', id="liste bliver JSON"),
    pytest.param({"active": None, "restarts": 123}, '{\n  "active": null,\n  "restarts": 123\n}', id="dict bliver JSON"),
    pytest.param(None, "null", id="None bliver null"),
    pytest.param(123, "123", id="tal bliver JSON"),
]

@pytest.mark.parametrize("value,expected",cases)
def test_tool_output(fake_tools, value, expected):
    fake_tools.returns("fake", value)
    tool = agent.run_tools(message(tool_use("abc", "fake")))
    assert len(tool) == 1
    assert tool[0]["content"] == expected
    assert tool[0]["is_error"] is False
    assert tool[0]["tool_use_id"] == "abc"

def test_unknown_tool_name():
    tool = agent.run_tools(message(tool_use("abc", "falsk")))
    assert len(tool) == 1
    assert "Ukendt værktøj" in tool[0]['content']
    assert tool[0]["is_error"] is True
    assert tool[0]["tool_use_id"] == "abc"

def test_known_tool_throws_exception(fake_tools):
    fake_tools.raises("fake",RuntimeError("Runtime error"))
    tool = agent.run_tools(message(tool_use("abc", "fake")))
    assert len(tool) == 1
    assert "Runtime error" in tool[0]['content']
    assert tool[0]["is_error"] is True
    assert tool[0]["tool_use_id"] == "abc"
    
def test_mixed_text_and_tool_use(fake_tools):
    fake_tools.returns("falsk", "falsk værdi")
    fake_tools.returns("fake", "fake value")
    tools = agent.run_tools(
        message(
            tool_use("abc", "falsk"),
            text("....."),
            tool_use("def", "fake")
        )
    )

    assert len(tools) == 2
    assert tools[0]["content"] == "falsk værdi"
    assert tools[0]["is_error"] is False
    assert tools[0]["tool_use_id"] == "abc"
    
    assert tools[1]["content"] == "fake value"
    assert tools[1]["is_error"] is False
    assert tools[1]["tool_use_id"] == "def"

def test_mixed_text_and_tool_use_one_fails(fake_tools):
    fake_tools.returns("falsk", "falsk værdi")
    fake_tools.raises("fake", RuntimeError("Runtime error"))
    tools = agent.run_tools(
        message(
            tool_use("def", "fake"),
            text("....."),
            tool_use("abc", "falsk"),
        )
    )

    assert len(tools) == 2
    assert "Runtime error" in tools[0]["content"]
    assert tools[0]["is_error"] is True
    assert tools[0]["tool_use_id"] == "def"
    assert tools[1]["content"] == "falsk værdi"
    assert tools[1]["is_error"] is False
    assert tools[1]["tool_use_id"] == "abc"

def test_key_value_pair_input(fake_tools):
    fake_tools.returns("fake", "fake value")
    tool = agent.run_tools(message(tool_use("abc", "fake", {"unit": "nginx"})))
    assert len(tool) == 1
    assert tool[0]['content'] == "fake value"
    assert tool[0]["is_error"] is False
    assert tool[0]["tool_use_id"] == "abc"
    assert fake_tools.calls == [('fake', {'unit': 'nginx'})]
