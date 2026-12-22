from pathlib import Path
import sys

sys.path.insert(0, "bindings/python")
from dao_kernel import (
    Agent, AgentPhase, AgentState, AgentStatus, Toolbox, Thought,
)


class FakeModule:
    def __init__(self, value=0, error=None):
        self.value = value
        self.error = error
        self.closed = False

    def call_i64(self, _symbol):
        if self.error:
            raise self.error
        return self.value

    def close(self):
        self.closed = True


class FakeRuntime:
    def __init__(self, value=0, error=None):
        self.module = FakeModule(value, error)

    def load(self, _payload):
        return self.module


def fake_thought(name="robot"):
    return Thought(name, [], b"fake-module", doc="test")


def test_agent_state_validation_and_reset():
    state = AgentState("robot", max_turns=3)
    assert state.status is AgentStatus.CREATED
    assert state.to_dict()["status"] == "created"
    state.current_turn = 2
    state.history.append({"turn": 1})
    state.reset()
    assert state.current_turn == 0
    assert state.history == []
    assert state.status is AgentStatus.CREATED


def test_agent_does_not_select_first_tool_without_match():
    agent = Agent("move the machine", max_turns=2)
    agent.register_tool("robot", fake_thought())
    assert agent._select_tool({"goal": agent.state.goal}) is None
    result = agent.run(FakeRuntime())
    assert result is None
    assert agent.state.status is AgentStatus.LIMIT_EXCEEDED
    assert agent.state.history[0]["action"]["type"] == "no_tool"


def test_agent_tool_result_is_not_goal_completion():
    agent = Agent(
        "robot",
        max_turns=2,
        outcome_evaluator=lambda _action: False,
    )
    agent.register_tool("robot", fake_thought())
    result = agent.run(FakeRuntime(value=0))
    assert result is None
    assert agent.state.status is AgentStatus.LIMIT_EXCEEDED
    observation = agent.state.history[0]["observation"]
    assert observation["execution_success"] is True
    assert observation["result"] == 0
    assert observation["outcome"] is False


def test_agent_completes_only_when_outcome_is_true():
    agent = Agent(
        "robot",
        outcome_evaluator=lambda action: action["result"] == 7,
    )
    agent.register_tool("robot", fake_thought())
    result = agent.run(FakeRuntime(value=7))
    assert result == 7
    assert agent.state.status is AgentStatus.COMPLETED
    assert agent.state.completed is True
    assert agent.state.current_turn == 1


def test_agent_missing_outcome_evaluator_fails_explicitly():
    agent = Agent("robot", max_turns=2)
    agent.register_tool("robot", fake_thought())
    assert agent.run(FakeRuntime(value=1)) is None
    assert agent.state.status is AgentStatus.FAILED
    assert "outcome_evaluator" in agent.state.error


def test_agent_callback_failure_is_recorded_not_fatal():
    agent = Agent("robot", outcome_evaluator=lambda _action: True)
    agent.register_tool("robot", fake_thought())
    agent.on(AgentPhase.ACT, lambda _data: (_ for _ in ()).throw(RuntimeError("callback boom")))
    assert agent.run(FakeRuntime(value=9)) == 9
    assert agent.state.status is AgentStatus.COMPLETED
    assert agent.state.callback_errors[0]["phase"] == "act"


def test_agent_repeated_run_requires_reset():
    agent = Agent("robot", outcome_evaluator=lambda _action: True)
    agent.register_tool("robot", fake_thought())
    assert agent.run(FakeRuntime(value=4)) == 4
    try:
        agent.run(FakeRuntime(value=5))
    except RuntimeError as exc:
        assert "reset" in str(exc)
    else:
        raise AssertionError("second run should require explicit reset")
    agent.state.reset()
    assert agent.run(FakeRuntime(value=5)) == 5


def test_toolbox_registration():
    toolbox = Toolbox()
    toolbox.add("robot", fake_thought())
    agent = Agent("robot", outcome_evaluator=lambda _action: True)
    toolbox.register_all(agent)
    assert "robot" in agent.tools
