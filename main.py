from assistant.qa_engine import SmartCourseAssistant


def main() -> None:
    bot = SmartCourseAssistant()
    print("计算机专业课智能学习助手（输入 exit 退出）")
    while True:
        try:
            question = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            break

        if question.lower() in {"exit", "quit", "q", "退出"}:
            print("已退出。")
            break

        result = bot.answer(question)
        print(f"助手：{result.answer}")


if __name__ == "__main__":
    main()
