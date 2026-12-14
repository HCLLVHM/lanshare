"""前端端到端冒烟：登录 → 列表 → 视图切换 → 上传 → 实时活动面板。

需要 playwright（pip install playwright && playwright install chromium）；
未安装时脚本会打印 skip 并以 0 退出。
"""
import os
import queue
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from audit import AuditLog
from config import Config
from server import create_server, stop_server
from share import ShareManager
from users import UserDB

PORT = 8898


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("skip: 未安装 playwright")
        return 0

    tmp = tempfile.mkdtemp(prefix="lanshare_e2e_")
    root = os.path.join(tmp, "share")
    os.makedirs(root)
    with open(os.path.join(root, "hello.txt"), "w") as f:
        f.write("hello")
    cfg = Config()
    cfg.share_dir = root
    cfg.port = PORT
    cfg.use_mdns = False
    cfg.mounts = [{"alias": "", "path": root, "mode": "rw"}]
    db = UserDB(os.path.join(tmp, "users.db"))
    db.ensure_admin("admin", "admin123")
    httpd = create_server(cfg, queue.Queue(), AuditLog(enabled=False), db,
                          ShareManager(os.path.join(tmp, "s.json")))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(0.4)
    base = f"http://127.0.0.1:{PORT}"
    fails = []

    def check(name, cond, detail=""):
        print(("  ok   " if cond else "  FAIL ") + name +
              (f"  [{detail}]" if detail and not cond else ""))
        if not cond:
            fails.append(name)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context()
            r = ctx.request.post(base + "/__api__/login",
                                 data={"username": "admin",
                                       "password": "admin123"})
            check("登录接口", r.status == 200, str(r.status))
            page = ctx.new_page()
            page.goto(base + "/", wait_until="networkidle")
            check("列表页加载", "hello.txt" in page.content())
            check("并发数注入", page.locator("body").get_attribute("data-parallel") == "3")
            page.goto(base + "/login", wait_until="networkidle")
            check("已登录访问登录页跳回首页",
                  page.url.rstrip("/") == base.rstrip("/"))
            check("实时活动面板", page.locator("#liveBox").count() == 1)
            check("视图切换按钮", page.locator(".view-toggle").count() == 1)
            page.click("li.file-row[data-name='hello.txt']", button="right")
            page.wait_for_timeout(150)
            check("右键菜单出现", page.locator("#ctxMenu").is_visible())
            page.click("#ctxMenu .ctx-item:has-text('属性')")
            page.wait_for_timeout(150)
            check("属性弹窗", "hello.txt" in page.locator("#modal").inner_text())
            page.keyboard.press("Escape")
            page.wait_for_timeout(100)
            page.click(".view-toggle")
            page.wait_for_timeout(150)
            check("切换网格视图", "grid-view" in page.locator("body").get_attribute("class"))
            page.click(".view-toggle")
            page.wait_for_timeout(150)
            check("切回列表视图",
                  "grid-view" not in (page.locator("body").get_attribute("class") or ""))
            page.click("#btnNewFolder")
            page.wait_for_timeout(200)
            check("新建文件夹按钮可用", page.locator("#modal").is_visible())
            page.keyboard.press("Escape")
            page.wait_for_timeout(100)
            up = os.path.join(tmp, "upload-me.txt")
            with open(up, "w") as f:
                f.write("uploaded by e2e")
            with page.expect_file_chooser(timeout=4000) as fc:
                page.click("#btnUpload")
            check("上传按钮打开文件选择", fc.value is not None)
            fc.value.set_files(up)
            page.wait_for_timeout(2500)
            check("实时活动出现记录",
                  page.locator("#liveList .ev").count() >= 1)
            check("上传后列表自动更新", "upload-me.txt" in page.content())
            check("上传后空态消失", not page.locator("#emptyState").is_visible())
            check("上传完成显示进度",
                  "上传完成" in page.locator("#progress").inner_text())
            page.goto(base + "/", wait_until="networkidle")
            check("上传后文件出现", "upload-me.txt" in page.content())
            up2 = os.path.join(tmp, "upload-copy.txt")
            with open(up2, "w") as f:
                f.write("uploaded by e2e")
            page.set_input_files("#fileInput", up2)
            page.wait_for_timeout(1500)
            check("相同内容秒传",
                  "upload-copy.txt" in page.content() and
                  "秒传 1" in page.locator("#progress").inner_text())
            page.evaluate("""async()=>{
              const f=new File(["restart-boundary"],"restart-q.txt",{type:"text/plain"});
              await qPut({file:f,relPath:"restart-q.txt",basePath:""},"e2e");
            }""")
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(3000)
            check("队列跨刷新自动续传", "restart-q.txt" in page.content())
            check("续传成功后队列清理",
                  page.evaluate("(async()=>{const r=await qAll();return r.filter(x=>x.name==='restart-q.txt').length})()") == 0)
            folder = os.path.join(tmp, "E2EFolder")
            os.makedirs(os.path.join(folder, "sub"))
            with open(os.path.join(folder, "a.txt"), "w") as f:
                f.write("folder a")
            with open(os.path.join(folder, "sub", "b.txt"), "w") as f:
                f.write("folder b")
            with page.expect_file_chooser(timeout=4000) as fc2:
                page.click("#btnUploadDir")
            check("上传文件夹按钮打开选择器", fc2.value is not None)
            check("文件夹选择器支持目录",
                  fc2.value.element.get_attribute("webkitdirectory") is not None)
            page.set_input_files("#dirInput", folder)
            page.wait_for_timeout(3500)
            page.goto(base + "/E2EFolder/", wait_until="networkidle")
            check("上传文件夹自动建子目录",
                  "a.txt" in page.content())
            page.goto(base + "/E2EFolder/sub/", wait_until="networkidle")
            check("上传文件夹保留层级", "b.txt" in page.content())
            page.evaluate("""async()=>{await uploadItems([], ['E2E空目录']);}""")
            page.wait_for_timeout(900)
            page.reload(wait_until="networkidle")
            check("空文件夹上传", "E2E空目录" in page.content())
            page.evaluate("""async()=>{
              await fetch('/__api__/mkdir',{method:'POST',
                headers:{'Content-Type':'application/json'},
                body:JSON.stringify({name:'DropHere',parent:''})});
            }""")
            page.goto(base + "/DropHere/", wait_until="networkidle")
            page.evaluate("""()=>{
              const dt=new DataTransfer();
              dt.items.add(new File(['body-drop'],'body-drop.txt',{type:'text/plain'}));
              document.body.dispatchEvent(new DragEvent('dragover',
                {bubbles:true,cancelable:true,dataTransfer:dt}));
              document.body.dispatchEvent(new DragEvent('drop',
                {bubbles:true,cancelable:true,dataTransfer:dt}));
            }""")
            page.wait_for_timeout(1800)
            check("页面任意位置拖拽上传到当前目录",
                  page.url.endswith("/DropHere/") and
                  "body-drop.txt" in page.content())
            page.goto(base + "/admin", wait_until="networkidle")
            page.wait_for_timeout(600)
            check("后台用户列表有数据", page.locator("tbody tr").count() >= 1)
            check("后台脚本无语法错误", page.locator("text=用户列表").count() >= 1)
            check("后台可选 editor 角色",
                  page.locator("#newRole option[value=editor]").count() == 1)
            page.goto(base + "/", wait_until="networkidle")
            page.evaluate("""async()=>{
              await fetch('/__api__/share-create',{method:'POST',
                headers:{'Content-Type':'application/json'},
                body:JSON.stringify({path:'hello.txt',ttl:0})});
            }""")
            page.wait_for_timeout(300)
            page.reload(wait_until="networkidle")
            page.click("#shareBtn")
            page.wait_for_timeout(400)
            check("分享管理弹窗", page.locator("#modal").is_visible())
            check("分享管理有记录", "hello.txt" in page.locator("#modalBody").inner_text())
            check("通用 api() 可用", page.evaluate("typeof api") == "function")
            before = page.locator("#modalBody .share-row").count()
            page.once("dialog", lambda d: d.accept())
            page.locator("#modalBody .share-row").first.locator(
                "button", has_text="删除").click()
            page.wait_for_timeout(500)
            check("分享删除生效",
                  page.locator("#modalBody .share-row").count() == before - 1)
            page.keyboard.press("Escape")
            page.click("#trashBtn")
            page.wait_for_timeout(300)
            check("个人回收站弹窗", page.locator("#modal").is_visible()
                  and "回收站" in page.locator("#modal").inner_text())
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)
            page.goto(base + "/admin", wait_until="networkidle")
            page.wait_for_timeout(500)
            page.click("text=回收站")
            page.wait_for_timeout(300)
            check("后台回收站可切换", page.locator("text=回收站").count() >= 1)
            page.goto(base + "/", wait_until="networkidle")
            page.evaluate("""async()=>{
              const f=new File(['resume-e2e'], 'resume-e2e.txt', {lastModified: 7});
              await qPut({file:f, relPath:''}, '');
            }""")
            page.wait_for_timeout(300)
            page.on("dialog", lambda d: d.accept())
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(2500)
            check("刷新后确认续传", "resume-e2e.txt" in page.content())
            page.evaluate("""async()=>{
              const old=document.body.dataset.user;
              document.body.dataset.user='someone-else';
              const f=new File(['foreign-e2e'], 'foreign-e2e.txt', {lastModified: 9});
              await qPut({file:f, relPath:''}, '');
              document.body.dataset.user=old;
            }""")
            page.wait_for_timeout(200)
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(2200)
            check("队列按用户隔离", "foreign-e2e.txt" not in page.content())
            page.evaluate("""()=>{UPLOAD.running=true;UPLOAD.pending=[{file:new File(['x'],'x.txt')}];
              UPLOAD.totalBytes=1;UPLOAD.doneBytes=0;UPLOAD.failures=[];}""")
            before = page.url
            page.click("#btnRefresh")
            page.wait_for_timeout(400)
            check("上传中刷新被拦截", page.url == before)
            check("刷新拦截有提示", "正在上传" in page.locator("#toast").inner_text())
            page.evaluate("()=>{UPLOAD.running=false;UPLOAD.pending=[];}")
            page.evaluate("""async()=>{
              const old=window.prompt;
              window.prompt=()=> '客厅 iPad';
              await renameDevice();
              window.prompt=old;
            }""")
            page.wait_for_timeout(400)
            check("设备改名生效",
                  page.locator("#deviceChip").inner_text() == "客厅 iPad")
            page.select_option(".langsel", "en")
            page.wait_for_timeout(900)
            check("语言切换立即生效",
                  "Upload files" in page.content()
                  and page.evaluate("document.documentElement.lang") == "en")
            page.select_option(".langsel", "zh")
            page.wait_for_timeout(900)
            page.evaluate("""async()=>{
              for(let i=0;i<8;i++){
                try{await apiPost('share-create',{path:'hello.txt',ttl:0});}catch(e){}
              }
            }""")
            page.reload(wait_until="networkidle")
            page.click("#shareBtn")
            page.wait_for_timeout(500)
            check("分享分页第一页",
                  page.locator("#shareListBody .share-row").count() == 6)
            page.click("#shareNext")
            page.wait_for_timeout(250)
            check("分享分页第二页",
                  page.locator("#shareListBody .share-row").count() >= 2)
            page.fill("#shareSearch", "zzz-no-match")
            page.wait_for_timeout(250)
            check("分享搜索空结果",
                  page.locator("#shareListBody .share-row").count() == 0)
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)
            browser.close()
    finally:
        stop_server(httpd)
        time.sleep(0.1)
    print("E2E:", "全部通过" if not fails else f"{len(fails)} 失败: {fails}")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
