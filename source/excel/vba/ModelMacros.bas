Attribute VB_Name = "ModelMacros"
Option Explicit

' Heat Recovery Retrofit model: macros behind the buttons on Toggles and Dashboard.
' Every macro puts the live case, switches and overrides back the way it found them.

Private Function Nm(ByVal n As String) As Range
    Set Nm = ThisWorkbook.Names(n).RefersToRange
End Function

Private Sub FastMode(ByVal turnOn As Boolean)
    On Error Resume Next
    With Application
        .ScreenUpdating = Not turnOn
        .EnableEvents = Not turnOn
        If turnOn Then
            .Calculation = xlCalculationManual
        Else
            .Calculation = xlCalculationAutomatic
            .StatusBar = False
        End If
    End With
End Sub

Private Sub Status(ByVal msg As String)
    On Error Resume Next
    Application.StatusBar = msg
End Sub

Private Sub ClearOverrides()
    On Error Resume Next
    Nm("Ovr_Gas").ClearContents
    Nm("Ovr_Capex").ClearContents
    Nm("MC_Gas").Value = 1
    Nm("MC_Carbon").Value = 1
    Nm("MC_Capex").Value = 1
    Nm("MC_Util").ClearContents
End Sub

Private Function Tri(ByVal a As Double, ByVal m As Double, ByVal b As Double) As Double
    Dim u As Double, f As Double
    If b <= a Then
        Tri = m
        Exit Function
    End If
    u = Rnd()
    f = (m - a) / (b - a)
    If u < f Then
        Tri = a + Sqr(u * (b - a) * (m - a))
    Else
        Tri = b - Sqr((1 - u) * (b - a) * (b - m))
    End If
End Function

' ------------------------------------------------------------------ protection
Private Sub ProtectAll(ByVal turnOn As Boolean)
    Dim ws As Worksheet
    On Error Resume Next
    For Each ws In ThisWorkbook.Worksheets
        If turnOn Then
            ws.Protect Password:="", DrawingObjects:=False, Contents:=True, Scenarios:=True, _
                UserInterfaceOnly:=True, AllowFormattingColumns:=True, AllowFormattingRows:=True
            ws.EnableOutlining = True
        Else
            ws.Unprotect Password:=""
        End If
    Next ws
End Sub

Private Function BeginEdit() As Boolean
    On Error Resume Next
    BeginEdit = ThisWorkbook.Worksheets("Toggles").ProtectContents
    If BeginEdit Then ProtectAll False
End Function

Private Sub EndEdit(ByVal relock As Boolean)
    If relock Then ProtectAll True
End Sub

Public Sub LockModel()
    ProtectAll False
    Nm("Model_Lock").Value = "Locked"
    ProtectAll True
    MsgBox "Model locked. Formulas are protected; blue input cells stay editable. No password is set.", vbInformation, "Lock model"
End Sub

Public Sub UnlockModel()
    ProtectAll False
    Nm("Model_Lock").Value = "Unlocked"
    MsgBox "Model unlocked.", vbInformation, "Unlock model"
End Sub

' ------------------------------------------------------------------ navigation
Private Sub GoTab(ByVal tabName As String)
    ThisWorkbook.Worksheets(tabName).Activate
    ThisWorkbook.Worksheets(tabName).Range("A1").Select
End Sub

Public Sub GoCover()
    GoTab "Cover"
End Sub

Public Sub GoDashboard()
    GoTab "Dashboard"
End Sub

Public Sub GoToggles()
    GoTab "Toggles"
End Sub

Public Sub GoRollUp()
    GoTab "Roll-Up"
End Sub

Public Sub GoChecks()
    GoTab "Checks"
End Sub

' ------------------------------------------------------------------ scenarios
Public Sub RunScenarios()
    Dim outRow As Range, keepCase As Variant, i As Long, j As Long, vals As Variant, relock As Boolean
    Set outRow = Nm("Scn_Out")
    keepCase = Nm("Live_Case_Name").Value
    relock = BeginEdit()
    On Error GoTo Fail
    FastMode True
    ClearOverrides
    For i = 1 To 7
        Status "Running case " & i & " of 7"
        Nm("Live_Case_Name").Value = Nm("Case_First").Offset(0, i - 1).Value
        Application.Calculate
        vals = Array(Nm("Case_First").Offset(0, i - 1).Value, Empty, Nm("Out_NPV_S1").Value, Nm("Out_NPV_S2").Value, Nm("Out_NPV_S4").Value, _
            Nm("Out_IRR_S2").Value, Empty, Nm("Out_PB_S2").Value, Nm("Recommended").Value, Nm("Live_Gas").Value, Nm("Live_Carbon").Value, _
            Nm("Live_Capex").Value, Format(Now, "yyyy-mm-dd hh:nn"))
        For j = 0 To 12
            If j <> 1 And j <> 6 Then outRow.Offset(i - 1, j).Value = vals(j)
        Next j
    Next i
    Nm("Live_Case_Name").Value = keepCase
    FastMode False
    EndEdit relock
    ThisWorkbook.Worksheets("Roll-Up").Activate
    outRow.Select
    MsgBox "Seven cases run. Results are on Roll-Up under Scenario outputs.", vbInformation, "Run scenarios"
    Exit Sub
Fail:
    Nm("Live_Case_Name").Value = keepCase
    FastMode False
    EndEdit relock
    MsgBox "Run scenarios stopped: " & Err.Description, vbExclamation, "Run scenarios"
End Sub

' ------------------------------------------------------------------ Monte Carlo
Public Sub RunMonteCarlo()
    Dim n As Long, i As Long, opt As String, seed As Double
    Dim gl As Double, gm As Double, gh As Double, cl As Double, cm As Double, ch As Double
    Dim kl As Double, km As Double, kh As Double, ul As Double, um As Double, uh As Double
    Dim g As Double, c As Double, k As Double, u As Double
    Dim res() As Variant, ws As Worksheet, relock As Boolean
    n = CLng(Nm("MC_Runs").Value)
    If n < 10 Then n = 10
    If n > 2000 Then n = 2000
    opt = CStr(Nm("Sel_Option").Value)
    Set ws = ThisWorkbook.Worksheets("MC")
    relock = BeginEdit()
    ClearOverrides
    Application.Calculate
    gl = Nm("MC_gas_lo").Value: gm = Nm("MC_gas_ml").Value: gh = Nm("MC_gas_hi").Value
    cl = Nm("MC_carbon_lo").Value: cm = Nm("MC_carbon_ml").Value: ch = Nm("MC_carbon_hi").Value
    kl = Nm("MC_capex_lo").Value: km = Nm("MC_capex_ml").Value: kh = Nm("MC_capex_hi").Value
    ul = Nm("MC_util_lo").Value: um = Nm("MC_util_ml").Value: uh = Nm("MC_util_hi").Value
    seed = Nm("MC_Seed").Value
    If seed <> 0 Then
        Rnd -1
        Randomize seed
    Else
        Randomize
    End If
    ReDim res(1 To n, 1 To 6)
    On Error GoTo Fail
    FastMode True
    For i = 1 To n
        g = Tri(gl, gm, gh)
        c = Tri(cl, cm, ch)
        k = Tri(kl, km, kh)
        u = Tri(ul, um, uh)
        Nm("MC_Gas").Value = g
        Nm("MC_Carbon").Value = c
        Nm("MC_Capex").Value = k
        Nm("MC_Util").Value = u
        Application.Calculate
        res(i, 1) = i
        res(i, 2) = g
        res(i, 3) = c
        res(i, 4) = k
        res(i, 5) = u
        res(i, 6) = Nm("Out_NPV_" & opt).Value
        If i Mod 25 = 0 Then Status "Monte Carlo run " & i & " of " & n
    Next i
    ClearOverrides
    ws.Range("B7").Resize(2000, 6).ClearContents
    ws.Range("B7").Resize(n, 6).Value = res
    Nm("MC_Source").Value = "Excel"
    Nm("MC_OptionRun").Value = opt
    FastMode False
    EndEdit relock
    ThisWorkbook.Worksheets("MC").Activate
    MsgBox n & " runs of " & opt & " done. P10 / P50 / P90 are on MC.", vbInformation, "Run Monte Carlo"
    Exit Sub
Fail:
    ClearOverrides
    FastMode False
    EndEdit relock
    MsgBox "Monte Carlo stopped: " & Err.Description, vbExclamation, "Run Monte Carlo"
End Sub

' ------------------------------------------------------------------ operating cases
Public Sub RunOperatingCases()
    Dim keepS As Variant, keepF As Variant, keepC As Variant
    Dim seasons As Variant, loads As Variant, conds As Variant
    Dim si As Long, fi As Long, ci As Long, r As Long, j As Long, outRow As Range, vals As Variant, relock As Boolean
    keepS = Nm("Op_Season").Value
    keepF = Nm("Op_Throughput").Value
    keepC = Nm("Op_Condition").Value
    seasons = Array("Winter", "Summer")
    loads = Array(1, 0.75, 0.5)
    conds = Array("Fouled", "Clean")
    Set outRow = Nm("Op_Matrix")
    relock = BeginEdit()
    On Error GoTo Fail
    FastMode True
    r = 0
    For si = 0 To 1
        For fi = 0 To 2
            For ci = 0 To 1
                Nm("Op_Season").Value = seasons(si)
                Nm("Op_Throughput").Value = loads(fi)
                Nm("Op_Condition").Value = conds(ci)
                Application.Calculate
                vals = Array(Nm("Out_Op_fired").Value, Nm("Out_Op_cool").Value, Nm("Out_Op_bypass").Value, _
                    Nm("Out_Op_divert").Value, Nm("Out_Op_flux").Value, Nm("Out_Op_met").Value)
                For j = 0 To 5
                    outRow.Offset(r, 3 + j).Value = vals(j)
                Next j
                r = r + 1
            Next ci
        Next fi
    Next si
    Nm("Op_Season").Value = keepS
    Nm("Op_Throughput").Value = keepF
    Nm("Op_Condition").Value = keepC
    FastMode False
    EndEdit relock
    ThisWorkbook.Worksheets("Operability").Activate
    outRow.Select
    MsgBox "Twelve operating cases rated. Excel and app columns sit side by side on Operability.", vbInformation, "Run operating cases"
    Exit Sub
Fail:
    Nm("Op_Season").Value = keepS
    Nm("Op_Throughput").Value = keepF
    Nm("Op_Condition").Value = keepC
    FastMode False
    EndEdit relock
    MsgBox "Operating cases stopped: " & Err.Description, vbExclamation, "Run operating cases"
End Sub

' ------------------------------------------------------------------ breakevens
Public Sub SolveBreakevens()
    Dim opt As String, target As Range, gasBE As Variant, capBE As Variant, relock As Boolean
    opt = CStr(Nm("Sel_Option").Value)
    Set target = Nm("Out_NPV_" & opt)
    relock = BeginEdit()
    On Error GoTo Fail
    Application.ScreenUpdating = False
    Application.Calculation = xlCalculationAutomatic
    ClearOverrides
    Nm("Ovr_Gas").Value = Nm("Live_Gas").Value
    If target.GoalSeek(Goal:=0, ChangingCell:=Nm("Ovr_Gas")) Then gasBE = Nm("Ovr_Gas").Value Else gasBE = "no solution"
    Nm("Ovr_Gas").ClearContents
    Nm("Ovr_Capex").Value = Nm("Live_Capex").Value
    If target.GoalSeek(Goal:=0, ChangingCell:=Nm("Ovr_Capex")) Then capBE = Nm("Out_Capex_" & opt).Value Else capBE = "no solution"
    Nm("Ovr_Capex").ClearContents
    Nm("BE_Out").Value = gasBE
    Nm("BE_Out").Offset(1, 0).Value = capBE
    Application.ScreenUpdating = True
    EndEdit relock
    ThisWorkbook.Worksheets("Roll-Up").Activate
    Nm("BE_Out").Select
    MsgBox "Breakevens for " & opt & " written on Roll-Up.", vbInformation, "Solve breakevens"
    Exit Sub
Fail:
    ClearOverrides
    Application.ScreenUpdating = True
    EndEdit relock
    MsgBox "Solve breakevens stopped: " & Err.Description, vbExclamation, "Solve breakevens"
End Sub

' ------------------------------------------------------------------ reset and export
Public Sub ResetToggles()
    Dim relock As Boolean
    relock = BeginEdit()
    Nm("Live_Case_Name").Value = Nm("Case_First").Value
    Nm("SwIn_CarbonPath").Value = "Legislated"
    Nm("In_Delay").Value = 0
    Nm("SwIn_Dep").Value = "Straight line"
    Nm("In_Hurdle").Value = 0.12
    Nm("SwIn_Carbon").Value = "On"
    Nm("SwIn_Tax").Value = "On"
    Nm("SwIn_Fouling").Formula = "%FOULING_FORMULA%"
    Nm("SwIn_Pump").Value = "On"
    Nm("SwIn_MidYear").Value = "Off"
    Nm("Sel_Option").Value = "S2"
    Nm("Sel_OpOption").Value = "S2"
    Nm("Op_Throughput").Value = 1
    Nm("Op_Season").Value = "Winter"
    Nm("Op_Condition").Value = "Fouled"
    Nm("Trip_Mode").Value = "%TRIP_DEFAULT%"
    ClearOverrides
    Application.Calculate
    EndEdit relock
    MsgBox "Back to the app case with default switches.", vbInformation, "Reset toggles"
End Sub

Private Function FolderExists(ByVal p As String) As Boolean
    On Error Resume Next
    FolderExists = (Len(p) > 0) And ((GetAttr(p) And vbDirectory) = vbDirectory)
End Function

Private Function LocalFolder() As String
    ' ThisWorkbook.Path is a web address when the file sits in OneDrive or SharePoint, and Excel
    ' cannot write a PDF there. Fall back to Downloads, then Documents, then the temp folder.
    Dim p As String, sh As Object
    p = ThisWorkbook.Path
    If LCase(Left(p, 4)) <> "http" And FolderExists(p) Then
        LocalFolder = p
        Exit Function
    End If
    p = Environ("USERPROFILE") & "\Downloads"
    If FolderExists(p) Then
        LocalFolder = p
        Exit Function
    End If
    On Error Resume Next
    Set sh = CreateObject("WScript.Shell")
    If Not sh Is Nothing Then p = sh.SpecialFolders("MyDocuments")
    On Error GoTo 0
    If FolderExists(p) Then LocalFolder = p Else LocalFolder = Environ("TEMP")
End Function

Public Sub ExportPDF()
    Dim folder As String, fileName As String, pick As Variant, keep As Object, relock As Boolean
    folder = LocalFolder()
    fileName = folder & Application.PathSeparator & "Heat Recovery Model " & Format(Now, "yyyy-mm-dd hhnn") & ".pdf"
    pick = Application.GetSaveAsFilename(InitialFileName:=fileName, FileFilter:="PDF file (*.pdf), *.pdf", Title:="Export PDF pack")
    If VarType(pick) = vbBoolean Then Exit Sub
    fileName = CStr(pick)
    If LCase(Left(fileName, 4)) = "http" Then fileName = LocalFolder() & Application.PathSeparator & Mid(fileName, InStrRev(fileName, "/") + 1)
    If LCase(Right(fileName, 4)) <> ".pdf" Then fileName = fileName & ".pdf"
    Set keep = ActiveSheet
    relock = BeginEdit()
    On Error GoTo Fail
    Application.ScreenUpdating = False
    ThisWorkbook.Activate
    ThisWorkbook.Worksheets(Array("Cover", "Dashboard", "Roll-Up", "Sensitivity", "Nomenclature", "Checks")).Select
    ActiveSheet.ExportAsFixedFormat Type:=xlTypePDF, Filename:=fileName, Quality:=xlQualityStandard, _
        IncludeDocProperties:=True, IgnorePrintAreas:=False, OpenAfterPublish:=False
    keep.Select
    Application.ScreenUpdating = True
    EndEdit relock
    If MsgBox("PDF pack saved:" & vbCrLf & fileName & vbCrLf & vbCrLf & "Open it now?", vbInformation + vbYesNo, "Export PDF pack") = vbYes Then
        ThisWorkbook.FollowHyperlink fileName
    End If
    Exit Sub
Fail:
    Dim msg As String
    msg = Err.Description
    On Error Resume Next
    keep.Select
    Application.ScreenUpdating = True
    EndEdit relock
    MsgBox "PDF export stopped: " & msg & vbCrLf & vbCrLf & _
        "If the PDF is open in a viewer, close it and try again. File > Export > Create PDF also works.", vbExclamation, "Export PDF pack"
End Sub

' ------------------------------------------------------------------ hurdle capital
Public Sub SolveHurdleCapital()
    Dim opt As String, target As Range, capH As Variant, relock As Boolean, h As Double, ok As Boolean
    opt = CStr(Nm("Sel_Option").Value)
    Set target = Nm("Out_IRR_" & opt)
    h = Nm("Hurdle").Value
    relock = BeginEdit()
    On Error GoTo Fail
    Application.ScreenUpdating = False
    Application.Calculation = xlCalculationAutomatic
    ClearOverrides
    Nm("Ovr_Capex").Value = Nm("Live_Capex").Value
    ok = target.GoalSeek(Goal:=h, ChangingCell:=Nm("Ovr_Capex"))
    capH = "no solution"
    If ok And IsNumeric(target.Value) Then
        If Abs(target.Value - h) < 0.0005 Then capH = Nm("Out_Capex_" & opt).Value
    End If
    Nm("Ovr_Capex").ClearContents
    Nm("BE_Out").Offset(2, 0).Value = capH
    Application.ScreenUpdating = True
    EndEdit relock
    ThisWorkbook.Worksheets("Roll-Up").Activate
    Nm("BE_Out").Offset(2, 0).Select
    MsgBox "Capital at which " & opt & " earns the " & Format(h, "0.0%") & " hurdle is on Roll-Up.", vbInformation, "Solve hurdle capital"
    Exit Sub
Fail:
    ClearOverrides
    Application.ScreenUpdating = True
    EndEdit relock
    MsgBox "Solve hurdle capital stopped: " & Err.Description, vbExclamation, "Solve hurdle capital"
End Sub

' ------------------------------------------------------------------ output log
Public Sub SnapshotOutputs()
    Const LOGN As Long = 15
    Dim lg As Range, i As Long, r As Long, j As Long, vals As Variant, relock As Boolean
    Set lg = Nm("Log_Out")
    relock = BeginEdit()
    On Error GoTo Fail
    Application.Calculate
    r = -1
    For i = 0 To LOGN - 1
        If Len(CStr(lg.Offset(i, 0).Value)) = 0 Then
            r = i
            Exit For
        End If
    Next i
    If r = -1 Then
        lg.Resize(LOGN - 1, 13).Value = lg.Offset(1, 0).Resize(LOGN - 1, 13).Value
        r = LOGN - 1
    End If
    vals = Array(Nm("Live_Case_Name").Value, Empty, Nm("Out_NPV_S1").Value, Nm("Out_NPV_S2").Value, Nm("Out_NPV_S4").Value, _
        Nm("Out_IRR_S2").Value, Empty, Nm("Out_PB_S2").Value, Nm("Recommended").Value, Nm("SwIn_CarbonPath").Value, _
        Nm("Live_Delay").Value, Nm("SwIn_Dep").Value, Format(Now, "yyyy-mm-dd hh:nn"))
    For j = 0 To 12
        If j <> 1 And j <> 6 Then lg.Offset(r, j).Value = vals(j)
    Next j
    EndEdit relock
    Status "Snapshot logged on Roll-Up"
    Exit Sub
Fail:
    EndEdit relock
    MsgBox "Snapshot stopped: " & Err.Description, vbExclamation, "Snapshot outputs"
End Sub

Public Sub ClearLog()
    Dim relock As Boolean
    relock = BeginEdit()
    Nm("Log_Out").Resize(15, 13).ClearContents
    EndEdit relock
End Sub

' ------------------------------------------------------------------ case stepping
Private Sub StepCase(ByVal d As Long)
    Dim i As Long, k As Long, cur As String, relock As Boolean
    cur = CStr(Nm("Live_Case_Name").Value)
    k = 0
    For i = 0 To 6
        If CStr(Nm("Case_First").Offset(0, i).Value) = cur Then
            k = i
            Exit For
        End If
    Next i
    k = (k + d + 7) Mod 7
    relock = BeginEdit()
    Nm("Live_Case_Name").Value = Nm("Case_First").Offset(0, k).Value
    Application.Calculate
    EndEdit relock
    Status "Live case: " & Nm("Live_Case_Name").Value
End Sub

Public Sub NextCase()
    StepCase 1
End Sub

Public Sub PrevCase()
    StepCase -1
End Sub

' ------------------------------------------------------------------ outline and checks
Private Sub ShowAllLevels(ByVal lvl As Long)
    Dim ws As Worksheet
    Application.ScreenUpdating = False
    On Error Resume Next
    For Each ws In ThisWorkbook.Worksheets
        ws.Outline.ShowLevels RowLevels:=lvl
    Next ws
    On Error GoTo 0
    Application.ScreenUpdating = True
End Sub

Public Sub ExpandAll()
    ShowAllLevels 8
End Sub

Public Sub CollapseAll()
    ShowAllLevels 1
End Sub

Public Sub CheckModel()
    Dim ws As Worksheet, r As Long, firstBad As Long, lastRow As Long, n As Long
    Application.CalculateFull
    n = Nm("Checks_Failing").Value
    If n = 0 Then
        MsgBox "All checks pass.", vbInformation, "Check model"
        Exit Sub
    End If
    Set ws = ThisWorkbook.Worksheets("Checks")
    lastRow = Nm("Checks_Failing").Row - 2
    For r = 8 To lastRow
        If Len(CStr(ws.Cells(r, 2).Value)) > 0 And IsNumeric(ws.Cells(r, 7).Value) And Len(CStr(ws.Cells(r, 7).Value)) > 0 Then
            If ws.Cells(r, 7).Value = 0 Then
                firstBad = r
                Exit For
            End If
        End If
    Next r
    ws.Activate
    If firstBad > 0 Then ws.Cells(firstBad, 2).Select
    MsgBox n & " check(s) failing. The first one is selected on Checks.", vbExclamation, "Check model"
End Sub
