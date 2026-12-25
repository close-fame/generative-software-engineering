"""Web 面板：实现「手机端联动」（Lab1 能力四）。

本地起一个 Flask 服务，手机在同一局域网即可访问，从手机发起任务、
查看进度、确认操作。不依赖桌面端常开的对话窗口。
"""
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template_string, request

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from assistant.agent.assistant import Assistant  # noqa: E402

app = Flask(__name__)
assistant = Assistant()

PAGE = """<!doctype html>
<html lang="zh">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>个人助手</title>
<style>
body{font-family:system-ui,sans-serif;max-width:720px;margin:24px auto;padding:0 16px;color:#222}
h1{font-size:20px}.card{border:1px solid #ddd;border-radius:10px;padding:16px;margin:16px 0}
label{display:block;margin:8px 0 4px;font-weight:600}
input,textarea,select{width:100%;padding:8px;border:1px solid #ccc;border-radius:6px;box-sizing:border-box}
button{background:#2563eb;color:#fff;border:none;padding:10px 16px;border-radius:6px;cursor:pointer;margin-top:8px}
pre{white-space:pre-wrap;background:#f6f7f8;padding:12px;border-radius:8px}
.row{display:flex;gap:8px}.row>*{flex:1}
</style></head>
<body>
<h1>🤖 会成长的个人助手</h1>

<div class="card">
<h2>Agent 模式（自主规划 + 工具调用）</h2>
<label>目标</label><textarea id="goal" rows="2" placeholder="给它一个目标，它会自己决定怎么做，例如：帮我规划明天的学习，并把我的目标记下来"></textarea>
<div class="row">
<div><label>努力程度</label><select id="effort2">
<option value="low">低</option><option value="normal" selected>中</option>
<option value="high">高</option></select></div>
</div>
<button onclick="runAgent()">让 Agent 执行</button>
<pre id="agentOut">Agent 的执行过程会显示在这里（每一步调了什么工具、结果如何）</pre>
</div>

<div class="card">
<h2>提问（支持算力换智力）</h2>
<label>问题</label><textarea id="q" rows="3" placeholder="你想问什么？"></textarea>
<div class="row">
<div><label>努力程度</label><select id="effort">
<option value="low">低</option><option value="normal" selected>中</option>
<option value="high">高</option></select></div>
</div>
<button onclick="ask()">提问</button>
<pre id="answer">回答会显示在这里</pre>
</div>

<div class="card">
<h2>收件箱（新邮件→拟草稿）</h2>
<button onclick="inbox()">检查新邮件</button>
<pre id="mail"></pre>
</div>

<div class="card">
<h2>事务办理</h2>
<button onclick="prep()">准备「课程替代申请」事务</button>
<pre id="txn"></pre>
</div>

<script>
async function ask(){
 const q=document.getElementById('q').value;
 const e=document.getElementById('effort').value;
 document.getElementById('answer').textContent='思考中...';
 const r=await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q,effort:e})});
 const j=await r.json();
 document.getElementById('answer').textContent=j.answer + (j.usage?'\\n\\n[token:'+JSON.stringify(j.usage)+']':'');
}
async function runAgent(){
 const g=document.getElementById('goal').value;
 const e=document.getElementById('effort2').value;
 document.getElementById('agentOut').textContent='Agent 正在自主执行...';
 const r=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({goal:g,effort:e})});
 const j=await r.json();
 let out='';
 if(j.steps){
  for(const s of j.steps){
   out += '[第'+s.round+'轮] 工具 '+s.tool+'\\n';
   if(s.args && Object.keys(s.args).length) out += '  参数: '+JSON.stringify(s.args)+'\\n';
   out += '  结果: '+String(s.result).slice(0,200)+'\\n\\n';
  }
 }
 out += '===== 最终答复 =====\\n'+j.answer;
 if(j.usage) out += '\\n\\n[共'+j.rounds+'轮, token:'+JSON.stringify(j.usage)+']';
 document.getElementById('agentOut').textContent=out;
}
async function inbox(){
 document.getElementById('mail').textContent='检查中...';
 const r=await fetch('/api/inbox');const j=await r.json();
 document.getElementById('mail').textContent=JSON.stringify(j,null,2);
}
async function prep(){
 document.getElementById('txn').textContent='准备中...';
 const r=await fetch('/api/prepare',{method:'POST'});const j=await r.json();
 document.getElementById('txn').textContent=JSON.stringify(j,null,2);
}
</script>
</body></html>"""


@app.route("/")
def index():
    return render_template_string(PAGE)


@app.route("/api/ask", methods=["POST"])
def api_ask():
    data = request.get_json()
    return jsonify(assistant.ask(data.get("question", ""), data.get("effort", "normal")))


@app.route("/api/run", methods=["POST"])
def api_run():
    from assistant.agent.agent import Agent
    data = request.get_json()
    agent = Agent()
    r = agent.run(data.get("goal", ""), effort=data.get("effort", "normal"))
    return jsonify(r)


@app.route("/api/inbox")
def api_inbox():
    return jsonify(assistant.process_incoming_mail())


@app.route("/api/prepare", methods=["POST"])
def api_prepare():
    from assistant.agent.transactions import example_affair
    a = example_affair()
    t = assistant.txn.prepare(a["name"], a["fields"], a["consequences"])
    return jsonify(t.to_dict())


if __name__ == "__main__":
    # host=0.0.0.0 允许手机通过局域网访问
    app.run(host="0.0.0.0", port=5000, debug=False)
