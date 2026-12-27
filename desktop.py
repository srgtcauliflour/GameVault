"""Local desktop operator console; Python Tk required."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
import subprocess,sys,threading,queue,webbrowser
from pathlib import Path
from vault import Vault
class Desktop:
    def __init__(self,root):
        self.root=root;root.title('GameVault — Preservation console');root.geometry('850x580')
        self.path=tk.StringVar(value=str(Path.home()/'GameVault'));self.quota=tk.StringVar(value='10');self.peers=tk.StringVar();self.status=tk.StringVar(value='Stopped');self.proc=None;self.events=queue.Queue();self.busy=False
        panel=ttk.Frame(root,padding=16);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='GAMEVAULT',font=('TkDefaultFont',22,'bold')).pack(anchor='w')
        for label,var in [('Storage directory',self.path),('Storage quota (GiB)',self.quota),('Trusted peer URLs (space separated)',self.peers)]:
            ttk.Label(panel,text=label).pack(anchor='w');ttk.Entry(panel,textvariable=var).pack(fill='x')
        bar=ttk.Frame(panel);bar.pack(fill='x',pady=12)
        for label,fn in [('Start node',self.start),('Stop',self.stop),('Import game',self.add),('Restore',self.restore),('Refresh',self.refresh),('Explorer',lambda:webbrowser.open('http://127.0.0.1:8080'))]:
            ttk.Button(bar,text=label,command=fn).pack(side='left')
        self.table=ttk.Treeview(panel,columns=('title','platform','size'),show='headings')
        for col in ('title','platform','size'):self.table.heading(col,text=col.title())
        self.table.pack(fill='both',expand=True);ttk.Label(panel,textvariable=self.status).pack(anchor='w')
        root.protocol('WM_DELETE_WINDOW',self.close);root.after(200,self.poll);self.refresh()
    def vault(self):return Vault(self.path.get(),int(self.quota.get())*1024**3)
    def refresh(self):
        try:
            records=self.vault().records();self.records={r['id']:r for r in records}
            self.table.delete(*self.table.get_children())
            for r in records:self.table.insert('', 'end',iid=r['id'],values=(r['game']['title'],r['game']['platform'],r['file']['size']))
        except Exception as e:messagebox.showerror('GameVault',str(e))
    def work(self,fn):
        if self.busy:return
        self.busy=True;self.status.set('Working…')
        def run():
            try:fn();self.events.put(('done','Completed'))
            except Exception as e:self.events.put(('done',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def add(self):
        if self.busy:return
        p=filedialog.askopenfilename()
        if not p:return
        g={}
        for k in ('title','platform','region','revision'):
            val=simpledialog.askstring('Game metadata',k.title())
            if not val:return
            g[k]=val
        rights=simpledialog.askstring('Distribution rights','public-domain, open-license or authorized')
        if rights not in ('public-domain','open-license','authorized'):return
        if not messagebox.askyesno('Confirm','Confirm you have permission to redistribute this file publicly.'):return
        v=self.vault();self.work(lambda:v.add(p,g,rights))
    def restore(self):
        selected=self.table.selection()
        if not selected or self.busy:return
        p=filedialog.asksaveasfilename()
        if p:
            v=self.vault();r=self.records[selected[0]];self.work(lambda:v.restore(r,p))
    def start(self):
        if self.proc and self.proc.poll() is None:return
        try:
            v=self.vault()
            if v.quota<0:raise ValueError('negative quota')
            self.proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name('node.py')),'--root',str(v.root),'--quota',str(v.quota),*self.peers.get().split()],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.status.set('Node starting on localhost:8080')
        except Exception as e:messagebox.showerror('GameVault',str(e))
    def stop(self):
        if self.proc and self.proc.poll() is None:self.proc.terminate()
        self.status.set('Stopped')
    def poll(self):
        while not self.events.empty():
            _,msg=self.events.get();self.busy=False;self.status.set(msg);self.refresh()
        if self.proc and self.proc.poll() is not None:
            self.status.set('Node exited: '+str(self.proc.returncode));self.proc=None
        self.root.after(200,self.poll)
    def close(self):
        if self.busy:
            messagebox.showinfo('GameVault','Wait for the active operation to finish.');return
        self.stop();self.root.destroy()
if __name__=='__main__':
    root=tk.Tk();Desktop(root);root.mainloop()
