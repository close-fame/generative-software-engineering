"""命令行入口：个人助手。

用法示例：
    python cli.py ask "什么是事件溯源" --effort high
    python cli.py add-note "作息习惯" "我习惯早睡早起"
    python cli.py search "早睡"
    python cli.py inbox                    # 检查新邮件并拟草稿
    python cli.py lab3 --iterations 2      # 蒸馏你自己
    python cli.py lab4                     # 递归自改进
    python cli.py web                      # 启动 Web 面板
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main():
    parser = argparse.ArgumentParser(description="会成长的个人助手")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("web", help="启动 Web 面板（手机可访问）")

    p_run = sub.add_parser("run", help="运行 Agent（自主规划+工具调用）")
    p_run.add_argument("goal")
    p_run.add_argument("--effort", default="normal", choices=["low", "normal", "high"])

    p_ask = sub.add_parser("ask", help="提问")
    p_ask.add_argument("question")
    p_ask.add_argument("--effort", default="normal", choices=["low", "normal", "high"])

    p_note = sub.add_parser("add-note", help="添加个人资料笔记")
    p_note.add_argument("title")
    p_note.add_argument("content")

    p_search = sub.add_parser("search", help="检索个人资料")
    p_search.add_argument("query")

    sub.add_parser("inbox", help="检查新邮件并拟草稿")

    p_lab3 = sub.add_parser("lab3", help="蒸馏你自己")
    p_lab3.add_argument("--iterations", type=int, default=2)

    sub.add_parser("lab4", help="递归自改进")

    args = parser.parse_args()

    if args.cmd == "web":
        from assistant.web.app import app
        app.run(host="0.0.0.0", port=5000, debug=False)
        return

    from assistant.agent.assistant import Assistant
    a = Assistant()

    if args.cmd == "run":
        from assistant.agent.agent import Agent
        agent = Agent()
        r = agent.run(args.goal, effort=args.effort)
        # 展示自主执行全过程
        for s in r["steps"]:
            print(f"[第{s['round']}轮] 调用工具 {s['tool']}")
            if s["args"]:
                print(f"    参数: {json.dumps(s['args'], ensure_ascii=False)}")
            print(f"    结果: {str(s['result'])[:200]}")
        print("\n===== 最终答复 =====")
        print(r["answer"])
        print(f"\n[共 {r['rounds']} 轮, token {r['usage']['total_tokens']}]")

    elif args.cmd == "ask":
        r = a.ask(args.question, effort=args.effort)
        print(r["answer"])
        print("\n[token]", json.dumps(r["usage"], ensure_ascii=False))

    elif args.cmd == "add-note":
        p = a.db.add_note(args.title, args.content)
        print(f"已保存：{p}")

    elif args.cmd == "search":
        hits = a.db.search(args.query)
        for h in hits:
            print(f"- [{h['title']}] {h['path']}\n  {h['snippet']}\n")

    elif args.cmd == "inbox":
        r = a.process_incoming_mail()
        print(json.dumps(r, ensure_ascii=False, indent=2))

    elif args.cmd == "lab3":
        from assistant.labs.lab3_distill import Distill
        d = Distill()
        r = d.distill(iterations=args.iterations)
        print(json.dumps(r, ensure_ascii=False, indent=2))

    elif args.cmd == "lab4":
        from assistant.labs.lab4_selfimprove import SelfImprove
        s = SelfImprove()
        r = s.analyze_and_improve()
        print(json.dumps(r, ensure_ascii=False, indent=2))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
