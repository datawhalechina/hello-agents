"""Run the local submission audit through the HelloAgents tool registry."""

from pathlib import Path
from tempfile import TemporaryDirectory

from hello_agents.tools import ToolRegistry, ToolResponse

from main import BountyTrailAgent, LocalMemory


def run_demo() -> int:
    with TemporaryDirectory(prefix="bounty-trail-helloagents-") as temporary:
        root = Path(temporary)
        artifact = root / "sample-deliverable.md"
        artifact.write_text("本機範例交付檔\n", encoding="utf-8")
        agent = BountyTrailAgent(LocalMemory(root / "memory"))
        task_id = "DEMO-HA"
        for command in (
            f"/add {task_id} HelloAgents 工具示範",
            f"/attach {task_id} {artifact}",
            f"/pr {task_id} https://github.com/example/hello-agents/pull/1",
        ):
            result = agent.handle(command)
            if not result.ok:
                print(result.message)
                return 1

        def audit_submission(task_id: str) -> ToolResponse:
            result = agent.handle(f"/check {task_id}")
            return ToolResponse.success(result.message, data={"ready": result.ok})

        registry = ToolRegistry()
        registry.register_function(
            audit_submission,
            name="audit_submission",
            description="核對本機交付檔的 SHA-256 與已記錄的 PR",
        )
        original = registry.execute_tool("audit_submission", task_id)
        print(original.text)

        artifact.write_text("交付檔已修改\n", encoding="utf-8")
        changed = registry.execute_tool("audit_submission", task_id)
        print(changed.text)
        return 0 if original.data == {"ready": True} and changed.data == {"ready": False} else 1


if __name__ == "__main__":
    raise SystemExit(run_demo())
