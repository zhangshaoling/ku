"""Agent execution state machine for the new Ku kernel."""
from __future__ import annotations

from enum import Enum
from typing import Any, Callable, Optional

from .thought import Thought, fnv1a


class AgentPhase(Enum):
    THINK = "think"
    ACT = "act"
    OBSERVE = "observe"
    RE_PLAN = "re_plan"


class AgentStatus(Enum):
    CREATED = "created"
    RUNNING = "running"
    WAITING = "waiting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    LIMIT_EXCEEDED = "limit_exceeded"


class AgentState:
    """Mutable state for one Agent run."""

    def __init__(self, goal: str, max_turns: int = 50):
        if not isinstance(goal, str) or not goal.strip():
            raise ValueError("goal must be a non-empty string")
        if not isinstance(max_turns, int) or isinstance(max_turns, bool) or max_turns < 1:
            raise ValueError("max_turns must be a positive integer")
        self.goal = goal
        self.max_turns = max_turns
        self.current_turn = 0
        self.phase = AgentPhase.THINK
        self.status = AgentStatus.CREATED
        self.completed = False
        self.result: Any = None
        self.error: Optional[str] = None
        self.history: list[dict] = []
        self.callback_errors: list[dict] = []

    def reset(self) -> None:
        """Start a fresh run while preserving the goal and turn budget."""
        if self.status is AgentStatus.RUNNING:
            raise RuntimeError("cannot reset an active Agent")
        self.current_turn = 0
        self.phase = AgentPhase.THINK
        self.status = AgentStatus.CREATED
        self.completed = False
        self.result = None
        self.error = None
        self.history.clear()
        self.callback_errors.clear()

    def to_dict(self) -> dict:
        return {
            "goal": self.goal,
            "turn": self.current_turn,
            "max_turns": self.max_turns,
            "phase": self.phase.value,
            "status": self.status.value,
            "completed": self.completed,
            "result": self.result,
            "error": self.error,
            "history_len": len(self.history),
            "callback_error_count": len(self.callback_errors),
        }


class Agent:
    """Run registered Thought tools with explicit completion evaluation.

    A successful tool call is not proof that the goal was achieved. The caller
    must provide outcome_evaluator to verify completion. No implicit first-tool
    fallback exists.
    """

    def __init__(
        self,
        goal: str,
        max_turns: int = 50,
        *,
        tool_selector: Optional[Callable[[str, dict[str, Thought]], Optional[str]]] = None,
        outcome_evaluator: Optional[Callable[[dict], Optional[bool]]] = None,
    ):
        self.state = AgentState(goal, max_turns)
        self.tools: dict[str, Thought] = {}
        self._callbacks: dict[AgentPhase, Callable] = {}
        self._runtime = None
        self._tool_selector = tool_selector
        self._outcome_evaluator = outcome_evaluator

    def register_tool(self, name: str, thought: Thought) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("tool name must be a non-empty string")
        self.tools[name] = thought

    def on(self, phase: AgentPhase, callback: Callable) -> None:
        if not callable(callback):
            raise TypeError("callback must be callable")
        self._callbacks[phase] = callback

    def run(self, runtime) -> Any:
        """Run once; call state.reset() before intentionally starting again."""
        if self.state.status is not AgentStatus.CREATED:
            raise RuntimeError("agent is not in CREATED state; resume a waiting Agent or reset it")
        self._runtime = runtime
        self.state.status = AgentStatus.RUNNING
        try:
            while self.state.current_turn < self.state.max_turns:
                self.state.current_turn += 1
                self.state.phase = AgentPhase.THINK
                thought = self._think()
                self._fire(AgentPhase.THINK, thought)
                if self.state.status is AgentStatus.CANCELLED:
                    break

                self.state.phase = AgentPhase.ACT
                action = self._act(thought)
                self._fire(AgentPhase.ACT, action)

                self.state.phase = AgentPhase.OBSERVE
                observation = self._observe(action)
                self._fire(AgentPhase.OBSERVE, observation)

                self.state.phase = AgentPhase.RE_PLAN
                self._re_plan(observation)
                self._fire(AgentPhase.RE_PLAN, observation)

                self.state.history.append({
                    "turn": self.state.current_turn,
                    "thought": thought,
                    "action": action,
                    "observation": observation,
                })

                if self.state.status is not AgentStatus.RUNNING:
                    break

            if self.state.status is AgentStatus.RUNNING:
                self.state.status = AgentStatus.LIMIT_EXCEEDED
                self.state.error = (
                    f"maximum turns exceeded ({self.state.max_turns}) "
                    "before the goal was verified"
                )
            return self.state.result if self.state.completed else None
        except Exception as exc:
            self.state.status = AgentStatus.FAILED
            self.state.error = str(exc)
            raise
        finally:
            self._runtime = None

    def cancel(self) -> bool:
        """Cancel an active run. Returns False when it is no longer running."""
        if self.state.status is not AgentStatus.RUNNING:
            return False
        self.state.status = AgentStatus.CANCELLED
        return True

    def resume(self, outcome: bool) -> Any:
        """Resolve a waiting outcome without executing the tool again."""
        if self.state.status is not AgentStatus.WAITING:
            raise RuntimeError("agent is not waiting for an outcome")
        if type(outcome) is not bool:
            raise TypeError("outcome must be bool")
        observation = self.state.history[-1]["observation"]
        observation["outcome"] = outcome
        observation["outcome_source"] = "external"
        self._re_plan(observation)
        return self.state.result if self.state.completed else None

    def _think(self) -> dict:
        return {
            "type": "start" if not self.state.history else "continue",
            "goal": self.state.goal,
        }

    def _act(self, thought: dict) -> dict:
        try:
            tool_name = self._select_tool(thought)
        except Exception as exc:
            return {"type": "tool_selection_error", "error": str(exc)}
        if tool_name is None:
            return {"type": "no_tool", "thought": thought}
        tool_thought = self.tools.get(tool_name)
        if tool_thought is None:
            return {"type": "tool_not_found", "tool": tool_name}

        try:
            module = self._runtime.load(tool_thought.module_bytes)
            try:
                result = module.call_i64(fnv1a("main"))
                return {"type": "tool_result", "tool": tool_name, "result": result}
            finally:
                module.close()
        except Exception as exc:
            return {"type": "tool_error", "tool": tool_name, "error": str(exc)}

    def _observe(self, action: dict) -> dict:
        action_type = action.get("type")
        if action_type in ("tool_error", "tool_selection_error"):
            return {"execution_success": False, "outcome": False, "error": action.get("error")}
        if action_type in ("no_tool", "tool_not_found"):
            return {
                "execution_success": False,
                "outcome": False,
                "error": action.get("error", "no eligible tool selected"),
            }
        if action_type != "tool_result":
            return {"execution_success": False, "outcome": False, "error": "unsupported action"}

        observation = {
            "execution_success": True,
            "outcome": None,
            "tool": action.get("tool"),
            "result": action.get("result"),
        }
        if self._outcome_evaluator is None:
            observation["error"] = "outcome_evaluator is required to verify goal completion"
            return observation
        try:
            outcome = self._outcome_evaluator(action)
            if outcome is not True and outcome is not False and outcome is not None:
                raise TypeError("outcome_evaluator must return True, False, or None")
            observation["outcome"] = outcome
        except Exception as exc:
            observation["error"] = f"outcome evaluation failed: {exc}"
        return observation

    def _re_plan(self, observation: dict) -> None:
        if self.state.status is AgentStatus.CANCELLED:
            return
        outcome = observation.get("outcome")
        if outcome is True:
            self.state.completed = True
            self.state.status = AgentStatus.COMPLETED
            self.state.result = observation.get("result")
        elif outcome is None:
            if observation.get("execution_success") is True and "error" not in observation:
                self.state.status = AgentStatus.WAITING
            else:
                self.state.status = AgentStatus.FAILED
                self.state.error = observation.get(
                    "error", "task outcome is unknown; refusing to claim completion"
                )
        elif observation.get("execution_success") is False:
            self.state.status = AgentStatus.FAILED
            self.state.error = observation.get("error", "tool execution failed")
        else:
            self.state.status = AgentStatus.FAILED
            self.state.error = "goal not met; no replanning policy is configured"

    def _select_tool(self, thought: dict) -> Optional[str]:
        if self._tool_selector is not None:
            selected = self._tool_selector(self.state.goal, dict(self.tools))
            if selected is not None and selected not in self.tools:
                raise ValueError(f"tool_selector returned unregistered tool: {selected}")
            return selected
        matches = [name for name in self.tools if name in self.state.goal]
        return matches[0] if len(matches) == 1 else None

    def _fire(self, phase: AgentPhase, data: Any) -> None:
        callback = self._callbacks.get(phase)
        if callback is None:
            return
        try:
            callback(data)
        except Exception as exc:
            self.state.callback_errors.append({
                "phase": phase.value,
                "error": str(exc),
                "turn": self.state.current_turn,
            })


class Toolbox:
    """A collection of tool Thoughts that can be registered with an Agent."""

    def __init__(self):
        self.tools: dict[str, Thought] = {}

    def add(self, name: str, thought: Thought) -> None:
        self.tools[name] = thought

    def register_all(self, agent: Agent) -> None:
        for name, thought in self.tools.items():
            agent.register_tool(name, thought)

    @staticmethod
    def from_directory(directory, pattern: str = "*.dao") -> "Toolbox":
        """Load all .dao files from a directory as tools."""
        from pathlib import Path
        toolbox = Toolbox()
        for path in sorted(Path(directory).glob(pattern)):
            thought = Thought.load(path)
            toolbox.tools[path.stem] = thought
        return toolbox
