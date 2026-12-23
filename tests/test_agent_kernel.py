import sys
from pathlib import Path

sys.path.insert(0, "bindings/python")
from dao_kernel import (
    Thought, Agent, AgentPhase, AgentState, AgentStatus, Toolbox, Runtime, fnv1a,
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
        self.loads = 0

    def load(self, _payload):
        self.loads += 1
        return self.module


def fake_thought(name="robot"):
    return Thought(name, [], b"fake-module", doc="test")


def _real_runtime():
    module_bytes = Path("demos/robot_control.dao").read_bytes()
    thought = Thought("robot_control", [], module_bytes, doc="robot")
    dll = Path("kernel/out/cmake/bin/libdao_kernel.dll")
    runtime = Runtime(dll)
    def stub(args, count):
        from dao_kernel import DaoValue, DAO_VALUE_I64
        return DaoValue(DAO_VALUE_I64, 0, 0)
    runtime.register_host_function(fnv1a("sensor_distance"), 0, stub)
    runtime.register_host_function(fnv1a("sensor_bearing"), 0, stub)
    runtime.register_host_function(fnv1a("actuate"), 2, stub)
    return runtime, thought


def test_agent_state():
    state = AgentState("test goal", max_turns=10)
    assert state.goal == "test goal"
    assert state.max_turns == 10
    assert state.current_turn == 0
    assert state.completed is False
    assert state.status is AgentStatus.CREATED
    assert state.phase == AgentPhase.THINK
    assert state.to_dict()["status"] == "created"


def test_agent_state_reset():
    state = AgentState("robot", max_turns=3)
    state.current_turn = 2
    state.history.append({"turn": 1})
    state.reset()
    assert state.current_turn == 0
    assert state.history == []
    assert state.status is AgentStatus.CREATED


def test_agent_basic():
    runtime, thought = _real_runtime()
    agent = Agent(
        "move robot", max_turns=3,
        tool_selector=lambda _goal, _tools: "robot",
        outcome_evaluator=lambda _action: True,
    )
    agent.register_tool("robot", thought)
    try:
        result = agent.run(runtime)
    finally:
        runtime.close()
    assert result is not None
    assert agent.state.status is AgentStatus.COMPLETED
    assert len(agent.state.history) == 1
    assert agent.state.history[0]["thought"]["type"] == "start"


def test_agent_callbacks():
    runtime, thought = _real_runtime()
    agent = Agent(
        "robot", max_turns=2,
        tool_selector=lambda _goal, _tools: "robot",
        outcome_evaluator=lambda _action: True,
    )
    agent.register_tool("robot", thought)
    phases_fired = []
    for phase in AgentPhase:
        agent.on(phase, lambda _data, p=phase: phases_fired.append(p))
    try:
        agent.run(runtime)
    finally:
        runtime.close()
    assert len(phases_fired) == 4
    assert set(phases_fired) == set(AgentPhase)


def test_agent_observe():
    runtime, thought = _real_runtime()
    agent = Agent(
        "robot", max_turns=1,
        tool_selector=lambda _goal, _tools: "robot",
        outcome_evaluator=lambda _action: True,
    )
    agent.register_tool("robot", thought)
    try:
        agent.run(runtime)
    finally:
        runtime.close()
    last_obs = agent.state.history[-1]["observation"]
    assert last_obs["execution_success"] is True
    assert last_obs["outcome"] is True


def test_agent_does_not_select_first_tool_without_match():
    agent = Agent("move the machine", max_turns=2)
    agent.register_tool("robot", fake_thought())
    assert agent._select_tool({"goal": agent.state.goal}) is None
    assert agent.run(FakeRuntime()) is None
    assert agent.state.status is AgentStatus.FAILED
    assert agent.state.history[0]["action"]["type"] == "no_tool"


def test_agent_tool_result_is_not_goal_completion():
    agent = Agent("robot", max_turns=2, outcome_evaluator=lambda _action: False)
    agent.register_tool("robot", fake_thought())
    assert agent.run(FakeRuntime(value=0)) is None
    assert agent.state.status is AgentStatus.FAILED
    assert agent.state.current_turn == 1
    observation = agent.state.history[0]["observation"]
    assert observation["execution_success"] is True
    assert observation["result"] == 0
    assert observation["outcome"] is False


def test_agent_completes_only_when_outcome_is_true():
    agent = Agent("robot", outcome_evaluator=lambda action: action["result"] == 7)
    agent.register_tool("robot", fake_thought())
    assert agent.run(FakeRuntime(value=7)) == 7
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


def test_toolbox():
    toolbox = Toolbox()
    toolbox.add("robot", fake_thought())
    agent = Agent("robot", outcome_evaluator=lambda _action: True)
    toolbox.register_all(agent)
    assert "robot" in agent.tools


def test_toolbox_from_directory():
    toolbox = Toolbox.from_directory("demos")
    assert len(toolbox.tools) >= 1
    assert "robot_control" in toolbox.tools



def test_agent_false_outcome_stops_without_repeating_tool():
    runtime = FakeRuntime(value=0)
    agent = Agent("robot", max_turns=4, outcome_evaluator=lambda _action: False)
    agent.register_tool("robot", fake_thought())

    assert agent.run(runtime) is None
    assert agent.state.status is AgentStatus.FAILED
    assert runtime.module.closed
    assert len(agent.state.history) == 1


def test_agent_runtime_budget_error_is_terminal_and_closes_module():
    runtime = FakeRuntime(error=RuntimeError("instruction budget exhausted"))
    agent = Agent("robot", outcome_evaluator=lambda _action: True)
    agent.register_tool("robot", fake_thought())

    assert agent.run(runtime) is None
    assert agent.state.status is AgentStatus.FAILED
    assert "instruction budget exhausted" in agent.state.error
    assert runtime.module.closed


def test_agent_waiting_resume_does_not_repeat_tool():
    runtime = FakeRuntime(value=0)
    agent = Agent("robot", outcome_evaluator=lambda _action: None)
    agent.register_tool("robot", fake_thought())

    assert agent.run(runtime) is None
    assert agent.state.status is AgentStatus.WAITING
    assert len(agent.state.history) == 1
    assert runtime.loads == 1
    assert runtime.module.closed

    assert agent.resume(True) == 0
    assert agent.state.status is AgentStatus.COMPLETED
    assert agent.state.history[0]["observation"]["outcome_source"] == "external"
    assert runtime.loads == 1


def test_agent_waiting_can_be_resolved_as_failed():
    agent = Agent("robot", outcome_evaluator=lambda _action: None)
    agent.register_tool("robot", fake_thought())

    assert agent.run(FakeRuntime(value=8)) is None
    assert agent.resume(False) is None
    assert agent.state.status is AgentStatus.FAILED
    assert agent.state.history[0]["observation"]["outcome"] is False


def test_agent_resume_rejects_invalid_state_and_outcome():
    agent = Agent("robot")
    try:
        agent.resume(True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("resume outside WAITING should fail")

    agent = Agent("robot", outcome_evaluator=lambda _action: None)
    agent.register_tool("robot", fake_thought())
    agent.run(FakeRuntime())
    try:
        agent.resume(1)
    except TypeError:
        pass
    else:
        raise AssertionError("non-bool outcome should fail")


def test_agent_cancel_from_callback_stops_before_tool_execution():
    runtime = FakeRuntime(value=9)
    agent = Agent("robot", outcome_evaluator=lambda _action: True)
    agent.register_tool("robot", fake_thought())
    agent.on(AgentPhase.THINK, lambda _data: agent.cancel())

    assert agent.run(runtime) is None
    assert agent.state.status is AgentStatus.CANCELLED
    assert agent.state.current_turn == 1
    assert agent.state.history == []


def test_agent_reset_is_rejected_during_run():
    agent = Agent("robot", outcome_evaluator=lambda _action: True)
    agent.register_tool("robot", fake_thought())
    agent.on(AgentPhase.THINK, lambda _data: agent.state.reset())

    assert agent.run(FakeRuntime(value=3)) == 3
    assert agent.state.status is AgentStatus.COMPLETED
    assert agent.state.current_turn == 1
    assert "cannot reset an active Agent" in agent.state.callback_errors[0]["error"]


def test_cli_agent_uses_explicit_tool_and_expected_result():
    from types import SimpleNamespace
    from unittest.mock import patch
    from dao_kernel import cli

    captured = {}

    class StubAgent:
        def __init__(self, goal, **kwargs):
            captured["goal"] = goal
            captured.update(kwargs)
            self.state = SimpleNamespace(current_turn=1, status=AgentStatus.COMPLETED, history=[])

        def register_tool(self, _name, _thought):
            pass

        def run(self, _runtime):
            return 42 if captured["outcome_evaluator"]({"result": 42}) else None

    class StubToolbox:
        @staticmethod
        def from_directory(_directory):
            return StubToolbox()

        def register_all(self, _agent):
            pass

    class StubRuntime:
        def __init__(self, _dll):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

    args = SimpleNamespace(goal="run robot", max_turns=3, tool="robot", expect=42, tools="demos")
    with patch.object(cli, "Agent", StubAgent), patch.object(cli, "Toolbox", StubToolbox), patch.object(cli, "Runtime", StubRuntime):
        cli.cmd_agent(args)

    assert captured["goal"] == "run robot"
    assert captured["tool_selector"]("run robot", {}) == "robot"
    assert captured["outcome_evaluator"]({"result": 42}) is True
    assert captured["outcome_evaluator"]({"result": 7}) is False


if __name__ == "__main__":
    raise SystemExit("Run with pytest tests/test_agent_kernel.py")
