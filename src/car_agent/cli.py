from __future__ import annotations

from car_agent.dialogue_runtime import DialogueRuntime


def main() -> None:
    runtime = DialogueRuntime()
    print("Car Agent MVP. 输入 exit 退出。")
    while True:
        user_text = input("你: ").strip()
        if user_text.lower() in {"exit", "quit"}:
            print("数字人: 再见。")
            return
        if not user_text:
            continue
        print(f"数字人: {runtime.handle(user_text)}")


if __name__ == "__main__":
    main()
