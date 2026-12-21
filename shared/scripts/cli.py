"""LearnLoop command-line front end."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from scripts import runtime, server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace")
    parser.add_argument("--goal")
    parser.add_argument("--topic")
    parser.add_argument("--host")
    parser.add_argument("--session")
    parser.add_argument("--registry", type=Path)
    parser.add_argument("action", choices=["scenes","init","state","submit","serve","report","overview",
                                           "migrate","register","bind","stats","summary"])
    args = parser.parse_args()
    try:
        if args.action=="scenes":
            from scripts.scenes import catalog
            result=catalog()
            if args.topic:
                from scripts.scenes import topics
                library = topics()[0].get(args.topic)
                if not library:
                    parser.error("知识库不可用，请核对 scenes 清单")
                result["reference"] = library["docs"]
            print(json.dumps(result,ensure_ascii=False,indent=2))
            if result["scene_errors"]:
                parser.error("请检查以上场景文件")
            return
        path = args.workspace
        if args.registry:
            from scripts.sessions import registry
            if args.action=="register":
                if not path:
                    parser.error("需要 --workspace")
                runtime.state(path)
                registry(args.registry,Path(path).expanduser().resolve())
                return print("已登记")
            if not path:
                path=registry(args.registry)
        if not path or args.action=="register":
            parser.error("请指定 --workspace 或 --registry")
        root=runtime.safe_root(path)
        action=args.action
        goal=args.goal
        if args.session or action=="bind":
            from scripts.sessions import bind, bound
            if not args.host or not args.session:
                parser.error("会话绑定需要 --host 和 --session")
            if action=="bind":
                if not goal:
                    parser.error("需要 --goal")
                bind(root,args.host,args.session,goal)
                return print("已绑定")
            goal=goal or bound(root,args.host,args.session)
        if action=="init":
            data=runtime.init(root)
        elif action=="migrate":
            from scripts.migrate import migrate
            data=migrate(root)
        elif action=="submit":
            body=json.load(sys.stdin)
            if not isinstance(body,dict):
                parser.error("命令必须是 JSON 对象")
            if body.get("kind") in ("automation","automation_run"):
                if not args.host or body["payload"].get("host")!=args.host:
                    parser.error("请指定匹配的 --host")
                if body.get("scope")!="global" and not goal:
                    parser.error("请指定自动化目标 --goal")
            data=runtime.command(root,body,goal)
        elif action=="overview":
            data=runtime.overview(root)
        else:
            data=runtime.state(root,goal)
            if action=="serve":
                return server.serve(root,goal)
            if action in ("report","stats","summary"):
                from scripts import progress
                from datetime import date
                if not data["goal_id"]:
                    parser.error("请指定 --goal")
                if action=="report":
                    return print(progress.report(data))
                data=(progress.statistics(data) if action=="stats" else
                      progress.feedback(data,str(date.today()),data["profile"].get("encourage",True),data["profile"].get("mentor","目标驱动")))
        print(json.dumps(data,ensure_ascii=False))
    except (ValueError,OSError,sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
