"""Local desktop operator console; Python Tk required."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
import subprocess,sys,threading,queue,webbrowser
from pathlib import Path
from vault import Vault
from policy import local_contribution,MIN_STORAGE
from desktop_settings import defaults,load,save,command,statistics
class Desktop:
    def __init__(self,root):
        self.root=root;root.title('GameVault — Preservation console');root.geometry('900x760')
        self.path=tk.StringVar(value=str(Path.home()/'GameVault'));self.quota=tk.StringVar(value='10');self.peers=tk.StringVar();self.status=tk.StringVar(value='Stopped');self.proc=None;self.events=queue.Queue();self.busy=False
        self.settings_path=Path.home()/'.gamevault'/'desktop.json'
        try:s=load(self.settings_path)
        except (OSError,ValueError,TypeError) as e:messagebox.showerror('Settings',str(e));s=defaults()
        self.path.set(s['root']);self.quota.set(str(s['quota']));self.peers.set(s['peers'])
        self.pins=tk.StringVar(value=s['pins']);self.cert=tk.StringVar(value=s['cert']);self.key=tk.StringVar(value=s['key']);self.secure=tk.BooleanVar(value=s['secure']);self.stats=tk.StringVar();self.contribution=tk.StringVar()
        self.auto_update=tk.BooleanVar(value=s['auto_update'])
        self.running_secure=False;self.local_explorer=None;self.explorer_root=None
        panel=ttk.Frame(root,padding=16);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='GAMEVAULT',font=('TkDefaultFont',22,'bold')).pack(anchor='w')
        for label,var in [('Storage directory',self.path),('Storage quota (GiB)',self.quota),('Trusted peer URLs (space separated)',self.peers)]:
            ttk.Label(panel,text=label).pack(anchor='w');ttk.Entry(panel,textvariable=var).pack(fill='x')
        ttk.Checkbutton(panel,text='Secure mode (pinned HTTPS peers)',variable=self.secure).pack(anchor='w')
        ttk.Checkbutton(panel,text='Automatically install updates when safe (uncheck for manual updates)',variable=self.auto_update).pack(anchor='w')
        for label,var in [('Pins JSON',self.pins),('TLS certificate',self.cert),('TLS private key',self.key)]:
            line=ttk.Frame(panel);line.pack(fill='x');ttk.Label(line,text=label,width=18).pack(side='left')
            ttk.Entry(line,textvariable=var).pack(side='left',fill='x',expand=True)
            ttk.Button(line,text='Browse',command=lambda v=var:self.choose(v)).pack(side='left')
        ttk.Label(panel,textvariable=self.stats).pack(anchor='w',pady=6)
        ttk.Label(panel,textvariable=self.contribution).pack(anchor='w')
        bar=ttk.Frame(panel);bar.pack(fill='x',pady=12)
        for label,fn in [('Start node',self.start),('Stop',self.stop),('Import game',self.add),('Restore',self.restore),('Refresh',self.refresh),('Explorer',self.explorer),('Downloads',self.download_explorer),('Save settings',self.save_settings)]:
            ttk.Button(bar,text=label,command=fn).pack(side='left')
        self.table=ttk.Treeview(panel,columns=('title','platform','size'),show='headings')
        for col in ('title','platform','size'):self.table.heading(col,text=col.title())
        self.table.pack(fill='both',expand=True);ttk.Label(panel,textvariable=self.status).pack(anchor='w')
        root.protocol('WM_DELETE_WINDOW',self.close);root.after(200,self.poll);self.refresh()
    def choose(self,var):
        p=filedialog.askopenfilename()
        if p:var.set(p)
    def settings(self):
        return dict(root=self.path.get(),quota=int(self.quota.get()),peers=self.peers.get(),pins=self.pins.get(),cert=self.cert.get(),key=self.key.get(),secure=self.secure.get(),auto_update=self.auto_update.get())
    def save_settings(self):
        try:save(self.settings_path,self.settings());self.status.set('Settings saved')
        except (OSError,ValueError) as e:messagebox.showerror('Settings',str(e))
    def explorer(self):
        try:
            from local_explorer import LocalExplorer
            v=self.vault()
            if self.local_explorer and self.explorer_root!=v.root:
                self.local_explorer.close();self.local_explorer=None
            if self.local_explorer is None:
                self.local_explorer=LocalExplorer(v);self.explorer_root=v.root
            webbrowser.open(self.local_explorer.url)
        except (OSError,ValueError) as e:messagebox.showerror('Explorer',str(e))
    def download_explorer(self):
        if not self.proc or self.proc.poll() is not None:
            messagebox.showinfo('Downloads','Start the network node first.');return
        webbrowser.open(('https' if self.running_secure else 'http')+'://127.0.0.1:8080/')
    def vault(self):return Vault(self.path.get(),int(self.quota.get())*1024**3)
    def refresh(self):
        try:
            v=self.vault();s=statistics(v);self.stats.set(f"{s['records']} records | {s['platforms']} platforms | {s['used']/1024**3:.3f} / {s['quota']/1024**3:.1f} GiB stored")
            c=local_contribution(v);self.contribution.set(f"Verified contribution: {c['populated']/1e9:.3f} / {c['required']/1e9:.3f} GB | Downloads: {'Unlocked' if c['eligible'] else 'Locked'}")
            records=v.records();self.records={r['id']:r for r in records}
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
        if not local_contribution(self.vault())['eligible']:
            messagebox.showinfo('Contribution required','Allocate 50 GB and populate the required verified data first.');return
        p=filedialog.asksaveasfilename()
        if p:
            v=self.vault();r=self.records[selected[0]];self.work(lambda:v.restore(r,p))
    def start(self):
        if self.proc and self.proc.poll() is None:return
        try:
            v=self.vault()
            if v.quota<MIN_STORAGE:raise ValueError('Allocate at least 50 GB to participate')
            s=self.settings();args=command(s);save(self.settings_path,s)
            with open(self.settings_path.with_name('node.log'),'ab') as log:
                self.proc=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT)
            self.running_secure=s['secure']
            self.status.set('Node starting on localhost:8080')
        except Exception as e:messagebox.showerror('GameVault',str(e))
    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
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
        if self.local_explorer:self.local_explorer.close()
        self.stop();self.root.destroy()
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--node':
        from node import main
        del sys.argv[1];main()
    else:
        root=tk.Tk();Desktop(root);root.mainloop()
