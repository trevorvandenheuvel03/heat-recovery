"""Runs the workbook macros in LibreOffice and prints what each one did.   python3 tests/test_macros.py [all|old|live|files|nav]

Message boxes and file dialogs are replaced by plain text, because there is nobody to click them. LibreOffice cannot test the
file dialogs or the PDF export; those need Excel. Needs excel/out/model.xlsx (build_model.py, then the recalculation)."""
import sys, re, shutil, os, subprocess, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "excel"))
import calcbook, uno
from com.sun.star.beans import PropertyValue
src=str(ROOT/'excel')
bas=open(src+'/vba/ModelMacros.bas').read()
b2=re.sub(r'(?m)^(\s*)MsgBox (.*?), vb\w+( \+ vb\w+)?, "([^"]*)"\s*$', r'\1Status \2', bas)
b2=re.sub(r'(?m)^(\s*)MsgBox (.*?), vb\w+, "([^"]*)"\s*$', r'\1Status \2', b2)
print("message boxes left:", len(re.findall(r'^\s*MsgBox',b2,re.M)))
# a file name without the dialog
i=b2.index('    Dim pick As Variant, f As String\n    If IsMac() Then'); j=b2.index('End Function',i)
b2=b2[:i]+'    AskFile = WithExt("/tmp/mt/" & baseName & ext, ext)\n'+b2[j:]
b2+='''
Public Sub TestFiles()
    Dim t As String
    t = "mac=" & IsMac() & " | " & MacOfficeFolder() & " | " & WithExt("/Users/x/a b.dxf.xlsx", ".dxf") & " | " & WithExt("/Users/x/c", ".pdf") & " | " & WithExt("/Users/x/D.PDF", ".pdf") & " | w1=" & CanWrite("/tmp/mt/ok.txt") & " | w2=" & CanWrite("/nowhere/no.txt")
    ThisWorkbook.Worksheets("Checks").Range("B5").Value = t
End Sub
'''
b2=b2.replace('Private Sub Status(ByVal msg As String)\n','Private Sub Status(ByVal msg As String)\n    On Error Resume Next\n    ThisWorkbook.Worksheets("Checks").Range("B5").Value = msg\n')
shutil.rmtree('/tmp/mt',ignore_errors=True); shutil.copytree(src,'/tmp/mt',ignore=shutil.ignore_patterns('out','assets')); open('/tmp/mt/vba/ModelMacros.bas','w').write(b2)
subprocess.run([sys.executable,'/tmp/mt/make_xlsm.py',src+'/out/model.xlsx',src+'/out/map.json','/tmp/mt/t.xlsm'],check=True,cwd='/tmp/mt',stdout=subprocess.DEVNULL)
b=calcbook.Book.__new__(calcbook.Book)
def load(path):
    import tempfile,time
    port=2900+os.getpid()%90
    prof=tempfile.mkdtemp()
    b.proc=subprocess.Popen(["soffice","--headless","--norestore",f"-env:UserInstallation=file://{prof}",f"--accept=socket,host=localhost,port={port};urp;"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            ctx=uno.getComponentContext().ServiceManager.createInstance("com.sun.star.bridge.UnoUrlResolver").resolve(f"uno:socket,host=localhost,port={port};urp;StarOffice.ComponentContext"); break
        except Exception: time.sleep(.5)
    b.desk=ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop",ctx)
    b.doc=b.desk.loadComponentFromURL("file://"+path,"_blank",0,(PropertyValue("Hidden",0,False,0),PropertyValue("MacroExecutionMode",0,4,0)))
load('/tmp/mt/t.xlsm'); b.calc()
sp=b.doc.getScriptProvider()
def run(n):
    try:
        s=sp.getScript(f"vnd.sun.star.script:VBAProject.ModelMacros.{n}?language=Basic&location=document"); s.invoke((),(),()); return "ok | "+str(b.get('Checks!B5'))
    except Exception as e: return "ERR "+str(e)[:400]
todo=sys.argv[1:] or ['all']
if 'all' in todo or 'live' in todo or 'files' in todo: print('TestFiles',run('TestFiles')); print('PrintDrawing',run('PrintDrawing')); print('ExportPDF',run('ExportPDF'))
if 'all' in todo or 'live' in todo:
    print('SwitchPipeSizes',run('SwitchPipeSizes'),b.get('Sel_Pipe')); print('again',run('SwitchPipeSizes'),b.get('Sel_Pipe'))
    print('SwitchLoopBasis',run('SwitchLoopBasis'),b.get('Sel_Loop'),b.get('Loop_Dp'),b.get('Loop_Oil')); print('again',run('SwitchLoopBasis'),b.get('Sel_Loop'))
    print('ExportLineList',run('ExportLineList'))
    for n in ('NextDrawing','NextDrawing','PrevDrawing','ZoomDrawing','ZoomDrawing','GoDrawings','GoPiping','GoSensitivity','GoCover'): print(n,run(n))
    b.put('Swp_Driver','Hot-oil supply temperature, °C'); b.put('Swp_From',150); b.put('Swp_To',165); b.put('Swp_N',4)
    print('RunSweep',run('RunSweep'))
    for i in range(5): print([ (round(b.get('Swp_Out',j,i),3) if isinstance(b.get('Swp_Out',j,i),float) else b.get('Swp_Out',j,i)) for j in range(14)])
    print('after sweep: on',b.get('Swp_On'),'value',b.get('Swp_Value'),'live oil',b.get('Live_Oil'),'stamp',b.get('Swp_Stamp'),b.errors()[:3],b.failing())
    print('ResetInputs',run('ResetInputs'),b.get('Sel_Option'),b.get('Sel_Pipe'))
if 'all' in todo or 'nav' in todo:
    for n in ('GoMap','GoDashboard','GoRollUp','GoInputs','GoChecks','GoBenefit','GoDCF','GoWaterfall','GoForecast'): print(n,run(n).split(' | ')[0],b.doc.CurrentController.ActiveSheet.Name)
    print('NextOption',[(run('NextOption').split(' | ')[0],b.get('Sel_Option'),round(b.get('NPV Waterfall!G15')/1e6,2),b.errors()[:2],b.failing()) for _ in range(3)])
if 'all' in todo or 'old' in todo:
    print("NextCase",run("NextCase"),b.get("Live_Case_Name")); print("PrevCase x2",run("PrevCase"),run("PrevCase"),b.get("Live_Case_Name"))
    print("ResetInputs",run("ResetInputs"),b.get("Live_Case_Name"),b.get("SwIn_Fouling"))
    u0=b.get("MC_Draws"); print("RunMonteCarlo",run("RunMonteCarlo"),u0,"->",b.get("MC_Draws"),b.get("MC_Draws",3,999)); b.calc(); print("P50",b.get("Monte Carlo!C9"),b.errors()[:3])
    before=[[b.get("Scn_Out",j,i) for i in range(9)] for j in range(9)]
    for j in range(9): b.cell("Scn_Out",j,1).Value=0
    print("RunScenarios",run("RunScenarios"))
    after=[[b.get("Scn_Out",j,i) for i in range(9)] for j in range(9)]
    same=all((x==y) if isinstance(x,str) else abs(x-y)<=1e-6*max(1,abs(x)) for p,q in zip(before,after) for x,y in zip(p,q))
    print("  differences:",[(j,i,x,y) for i,(p,q) in enumerate(zip(before,after)) for j,(x,y) in enumerate(zip(p,q)) if not ((x==y) if isinstance(x,str) else abs(x-y)<=1e-6*max(1,abs(x)))][:6])
    print("  S2 NPV by case",[round(q[1]/1e6,2) for q in after],"same as prefill:",same,"| live",b.get("Live_Case_Name"),"|",b.get("Case_Key",0,-3) or "")
    b.put("Case_First",b.get("Case_First")); b.cell("Case_First",0,2).Value=3.5; b.calc()
    st=lambda: next(b.get(f"Inputs!B{r}") for r in range(50,70) if str(b.get(f"Inputs!B{r}") or "").startswith(("Up","Inputs have","The model","Press")))
    print("  gas price of case 1 set to 3.50: NPV",round(b.get("Show_NPV")/1e6,3),"| status:",st()); b.cell("Case_First",0,2).Value=2.73; b.calc(); print("  back to 2.73:",st())
    print("RunOperatingCases",run("RunOperatingCases"),[round(b.get("Op_Matrix",3,i),1) for i in range(12)])
    print("SolveBreakevens",run("SolveBreakevens"),b.get("BE_Out"),b.get("BE_Out",0,1))
    print("SolveHurdleCapital",run("SolveHurdleCapital"),b.get("BE_Out",0,2))
    for k in range(8): b.put("Live_Case_Name",b.get("Case_First",k%9)); r=run("SnapshotOutputs")
    print("Snapshot x8",r); [print("   ",[b.get("Log_Out",c,q) for c in range(14)]) for q in (0,5)]; print("ClearLog",run("ClearLog"),b.get("Log_Out")); b.put("Live_Case_Name",b.get("Case_First"))
    print("Lock",run("LockModel"),b.get("Model_Lock"),"NextCase locked",run("NextCase"),b.get("Live_Case_Name"),"Unlock",run("UnlockModel"),b.get("Model_Lock"))
    print("Expand/Collapse",run("ExpandAll"),run("CollapseAll"),"Check",run("CheckModel"))
b.__exit__()
