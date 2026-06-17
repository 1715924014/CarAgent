from __future__ import annotations

from car_agent.dialogue_runtime import DialogueRuntime


CONFIRMATION_INPUTS = {"确认", "确定", "继续"}


def main() -> None:
    runtime = DialogueRuntime()
    print("Car Agent MVP. 输入 exit 退出。")
    while True:
        try:
            user_text = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            print("数字人: 再见。")
            return
        if user_text.lower() in {"exit", "quit"}:
            print("数字人: 再见。")
            return
        if not user_text:
            continue
        if user_text in CONFIRMATION_INPUTS:
            print(f"数字人: {runtime.handle(user_text, user_confirmed=True)}")
            continue
        print(f"数字人: {runtime.handle(user_text)}")


if __name__ == "__main__":
    main()
