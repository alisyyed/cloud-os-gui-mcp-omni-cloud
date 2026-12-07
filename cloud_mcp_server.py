#!/usr/bin/env python3
import base64, hashlib, json, os, shutil, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
TOOLS = [
  {'name': 'os_shell_exec', 'description': 'Execute a Linux command inside the Cloud Debian OS container.', 'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string'}}}},
  {'name': 'os_qemu_multiarch_run', 'description': 'Run or inspect ARM64/MIPS/RISC-V binaries via qemu-user-static.', 'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string'}}}},
  {'name': 'gui_desktop_status', 'description': 'Check live Xvfb/Fluxbox/noVNC desktop status, RAM usage, and browser VNC info.', 'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string'}}}},
  {'name': 'gui_screenshot_base64', 'description': 'Capture a live PNG screenshot of the :99 X11 desktop via scrot.', 'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string'}}}},
  {'name': 'gui_computer_use_action', 'description': 'Send GUI actions (click X Y, type TEXT, key KEYSYM, launch APP) to :99 via xdotool.', 'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string'}}}},
]
def _boot_gui_stack():
  env = dict(os.environ); env['DISPLAY'] = ':99'
  for cmd in [
    ['Xvfb', ':99', '-screen', '0', '1280x720x16'],
    ['fluxbox'],
    ['x11vnc', '-display', ':99', '-forever', '-nopw', '-shared', '-rfbport', '5900'],
    ['websockify', '--web=/usr/share/novnc', '6080', '127.0.0.1:5900'],
  ]:
    if shutil.which(cmd[0]):
      try: subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(0.4)
      except Exception: pass
def run_tool(name, q):
  env = dict(os.environ); env['DISPLAY'] = ':99'
  if name == 'gui_desktop_status':
    mem = subprocess.run(['free', '-m'], capture_output=True, text=True).stdout
    qemus = [b for b in ['qemu-aarch64-static','qemu-arm-static','qemu-mips-static','qemu-riscv64-static'] if shutil.which(b)]
    return {'status': 'CLOUD_OS_GUI_ONLINE', 'display': ':99', 'novnc_port': 6080, 'qemu_arches': qemus, 'memory_mb': mem}
  if name == 'gui_screenshot_base64':
    out_png = '/tmp/desktop_cap.png'
    subprocess.run(['scrot', '-o', out_png], env=env, check=False, timeout=10)
    if os.path.exists(out_png):
      raw = open(out_png, 'rb').read()
      return {'ok': True, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'png_base64_preview': base64.b64encode(raw).decode('ascii')[:8000]}
    return {'ok': False, 'error': 'scrot capture failed'}
  if name == 'gui_computer_use_action':
    parts = (q or '').strip().split()
    if not parts: return {'ok': False, 'usage': 'click X Y | type TEXT | key Return | launch xterm'}
    act = parts[0].lower()
    if act == 'click' and len(parts) >= 3: cmd = ['xdotool', 'mousemove', parts[1], parts[2], 'click', '1']
    elif act == 'type': cmd = ['xdotool', 'type', '--delay', '20', ' '.join(parts[1:])]
    elif act == 'key' and len(parts) >= 2: cmd = ['xdotool', 'key', parts[1]]
    elif act == 'launch' and len(parts) >= 2:
      subprocess.Popen(parts[1:], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
      return {'ok': True, 'launched': parts[1:]}
    else: return {'ok': False, 'error': 'Unknown action'}
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=15)
    return {'ok': p.returncode == 0, 'cmd': cmd, 'stdout': p.stdout, 'stderr': p.stderr}
  if name == 'os_qemu_multiarch_run':
    p = subprocess.run(['sh', '-c', q or 'ls -1 /usr/bin/qemu-*-static'], capture_output=True, text=True, timeout=30)
    return {'ok': p.returncode == 0, 'stdout': p.stdout[:10000], 'stderr': p.stderr[:2000]}
  p = subprocess.run(['sh', '-c', q or 'uname -a && free -m'], capture_output=True, text=True, timeout=30)
  return {'ok': p.returncode == 0, 'stdout': p.stdout[:12000], 'stderr': p.stderr[:2000]}
class H(BaseHTTPRequestHandler):
  def do_GET(self):
    self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers()
    self.wfile.write(json.dumps({'status':'CLOUD_OS_GUI_DOCKER_MCP_ONLINE','tools':len(TOOLS),'display':':99'}).encode())
  def do_POST(self):
    n = int(self.headers.get('Content-Length','0')); b = json.loads(self.rfile.read(n) or b'{}')
    rid, m, p = b.get('id',1), b.get('method',''), b.get('params') or {}
    if m == 'initialize': res = {'protocolVersion':'2025-03-26','capabilities':{'tools':{'listChanged':True}},'serverInfo':{'name':'cloud-os-gui-mcp','version':'9.0.0'}}
    elif m == 'tools/list': res = {'tools': TOOLS}
    elif m == 'tools/call': res = {'content':[{'type':'text','text':json.dumps(run_tool(p.get('name',''), str((p.get('arguments') or {}).get('query',''))), indent=2)}]}
    else: res = {}
    self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers()
    self.wfile.write(json.dumps({'jsonrpc':'2.0','id':rid,'result':res}).encode())
if __name__ == '__main__':
  threading.Thread(target=_boot_gui_stack, daemon=True).start()
  port = int(os.environ.get('PORT', '8787'))
  ThreadingHTTPServer(('0.0.0.0', port), H).serve_forever()
