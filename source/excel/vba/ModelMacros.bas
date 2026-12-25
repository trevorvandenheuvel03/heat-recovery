Attribute VB_Name = "ModelMacros"
Option Explicit

Private dxFile As Integer                 ' the open DXF file (Export DXF)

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
    Nm("Swp_On").Value = 0
    Nm("Swp_Value").ClearContents
End Sub

' Number of cases on Toggles: headings run to the right of Case_First until the first blank.
Private Function CaseCount() As Long
    Dim k As Long
    Do While Len(CStr(Nm("Case_First").Offset(0, k).Value)) > 0 And k < 30
        If CStr(Nm("Case_First").Offset(0, k).Value) = "Live" Then Exit Do
        k = k + 1
    Loop
    CaseCount = k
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

Public Sub GoFlow()
    GoTab "Flow"
End Sub

Public Sub GoLiveDrawings()
    GoTab "GA_Live"
End Sub

Public Sub GoDrawings()
    GoTab "Drawings"
End Sub

Public Sub GoPiping()
    GoTab "Piping"
End Sub

Public Sub GoSweep()
    GoTab "Sweep"
End Sub

' ------------------------------------------------------------------ scenarios
Public Sub RunScenarios()
    Dim outRow As Range, keepCase As Variant, i As Long, j As Long, vals As Variant, relock As Boolean, nc As Long
    Set outRow = Nm("Scn_Out")
    nc = CaseCount()
    keepCase = Nm("Live_Case_Name").Value
    relock = BeginEdit()
    On Error GoTo Fail
    FastMode True
    ClearOverrides
    For i = 1 To nc
        Status "Redesigning the plant for case " & i & " of " & nc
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
    MsgBox nc & " cases run. Results are on Roll-Up under Scenario outputs.", vbInformation, "Run scenarios"
    Exit Sub
Fail:
    Nm("Live_Case_Name").Value = keepCase
    FastMode False
    EndEdit relock
    MsgBox "Run scenarios stopped: " & Err.Description, vbExclamation, "Run scenarios"
End Sub

' ------------------------------------------------------------------ Monte Carlo
Public Sub RunMonteCarlo()
    ' The 1,000 runs on MC are live formulas. This macro replaces the random numbers behind them.
    Const MCN As Long = 1000
    Dim u() As Variant, i As Long, j As Long, relock As Boolean
    ReDim u(1 To MCN, 1 To 4)
    Randomize
    For i = 1 To MCN
        For j = 1 To 4
            u(i, j) = Rnd()
        Next j
    Next i
    relock = BeginEdit()
    On Error GoTo Fail
    FastMode True
    ClearOverrides
    Nm("MC_Draws").Resize(MCN, 4).Value = u
    FastMode False
    Application.Calculate
    EndEdit relock
    ThisWorkbook.Worksheets("MC").Activate
    MsgBox "New set of 1,000 random draws. P10, P50 and P90 are on MC.", vbInformation, "New Monte Carlo draw"
    Exit Sub
Fail:
    FastMode False
    EndEdit relock
    MsgBox "Monte Carlo stopped: " & Err.Description, vbExclamation, "New Monte Carlo draw"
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
    MsgBox "Twelve operating cases rated. Results are on Operability.", vbInformation, "Run operating cases"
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
    Nm("SwIn_Fouling").Value = "%FOULING_DEFAULT%"
    Nm("SwIn_Pump").Value = "On"
    Nm("SwIn_MidYear").Value = "Off"
    Nm("Sel_Option").Value = "S2"
    Nm("Sel_OpOption").Value = "S2"
    Nm("Op_Throughput").Value = 1
    Nm("Op_Season").Value = "Winter"
    Nm("Op_Condition").Value = "Fouled"
    Nm("Trip_Mode").Value = "%TRIP_DEFAULT%"
    Nm("Sel_Pipe").Value = "As drawn"
    Nm("Sel_Loop").Value = "Design values"
    Nm("Sel_GA").Value = "Amine reboiler"
    Nm("Sel_GADim").Value = "On"
    Nm("Sel_GATube").Value = "On"
    ClearOverrides
    Application.Calculate
    EndEdit relock
    MsgBox "Back to case 1 with default switches.", vbInformation, "Reset toggles"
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
    Dim fileName As String, keep As Object, relock As Boolean
    fileName = AskFile("Heat Recovery Model " & Format(Now, "yyyy-mm-dd hhnn"), ".pdf", "PDF file (*.pdf), *.pdf", "Export PDF pack")
    If Len(fileName) = 0 Then Exit Sub
    Set keep = ActiveSheet
    relock = BeginEdit()
    On Error GoTo Fail
    Application.ScreenUpdating = False
    ThisWorkbook.Activate
    ThisWorkbook.Worksheets(Array("Cover", "Dashboard", "Roll-Up", "Sensitivity", "Nomenclature", "Checks")).Select
    fileName = SavePDF(ActiveSheet, fileName)
    keep.Select
    Application.ScreenUpdating = True
    EndEdit relock
    OfferToOpen "PDF pack saved", fileName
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
    Dim i As Long, k As Long, nc As Long, cur As String, relock As Boolean
    cur = CStr(Nm("Live_Case_Name").Value)
    k = 0
    nc = CaseCount()
    For i = 0 To nc - 1
        If CStr(Nm("Case_First").Offset(0, i).Value) = cur Then
            k = i
            Exit For
        End If
    Next i
    k = (k + d + nc) Mod nc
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
        ws.Outline.ShowLevels RowLevels:=lvl, ColumnLevels:=lvl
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

' ------------------------------------------------------------------ files
Private Function IsMac() As Boolean
    IsMac = (Application.PathSeparator = "/")
End Function

Private Function MacOfficeFolder() As String
    ' The folder Excel for Mac may always write to.
    Dim p As String, k As Long
    p = Environ("HOME")
    k = InStr(p, "/Library/")
    If k > 0 Then p = Left(p, k - 1)
    MacOfficeFolder = p & "/Library/Group Containers/UBF8T346G9.Office/"
End Function

Private Function CanWrite(ByVal f As String) As Boolean
    ' Excel for Mac asks for access to a folder the first time a macro writes there.
    Dim n As Integer
    On Error Resume Next
    n = FreeFile
    Open f For Output As #n
    CanWrite = (Err.Number = 0)
    Close #n
End Function

Private Function WithExt(ByVal f As String, ByVal ext As String) As String
    Dim x As Variant
    For Each x In Array(".xlsm", ".xlsx", ".xlsb", ".xls")
        If LCase(Right(f, Len(x))) = x Then f = Left(f, Len(f) - Len(x))
    Next x
    If LCase(Right(f, Len(ext))) <> ext Then f = f & ext
    WithExt = f
End Function

Private Function AskFile(ByVal baseName As String, ByVal ext As String, ByVal filt As String, ByVal ttl As String) As String
    ' Asks where to save. On Windows it falls back to a local folder when the workbook sits in OneDrive or
    ' SharePoint. Excel for Mac takes a file name only: no filter and no start folder.
    Dim pick As Variant, f As String
    If IsMac() Then
        On Error Resume Next
        pick = Application.GetSaveAsFilename(InitialFileName:=baseName & ext)
        If Err.Number <> 0 Then pick = MacOfficeFolder() & baseName & ext
        On Error GoTo 0
        If VarType(pick) = vbBoolean Then Exit Function
        f = WithExt(CStr(pick), ext)
        If Not CanWrite(f) Then f = MacOfficeFolder() & Mid(f, InStrRev(f, "/") + 1)
        AskFile = f
        Exit Function
    End If
    pick = Application.GetSaveAsFilename(InitialFileName:=LocalFolder() & Application.PathSeparator & baseName & ext, FileFilter:=filt, Title:=ttl)
    If VarType(pick) = vbBoolean Then Exit Function
    f = CStr(pick)
    If LCase(Left(f, 4)) = "http" Then f = LocalFolder() & Application.PathSeparator & Mid(f, InStrRev(f, "/") + 1)
    AskFile = WithExt(f, ext)
End Function

Private Function SavePDF(ByVal sh As Object, ByVal f As String) As String
    ' Writes the PDF and returns where it went. A Mac can refuse the chosen folder: then the Office folder is used.
    If Not IsMac() Then
        sh.ExportAsFixedFormat Type:=xlTypePDF, Filename:=f, Quality:=xlQualityStandard, IncludeDocProperties:=True, IgnorePrintAreas:=False, OpenAfterPublish:=False
        SavePDF = f
        Exit Function
    End If
    On Error Resume Next
    sh.ExportAsFixedFormat Type:=xlTypePDF, Filename:=f, Quality:=xlQualityStandard, IncludeDocProperties:=True, IgnorePrintAreas:=False
    If Err.Number <> 0 Then
        Err.Clear
        On Error GoTo 0
        f = MacOfficeFolder() & Mid(f, InStrRev(f, "/") + 1)
        sh.ExportAsFixedFormat Type:=xlTypePDF, Filename:=f, Quality:=xlQualityStandard, IncludeDocProperties:=True, IgnorePrintAreas:=False
    End If
    SavePDF = f
End Function

Private Sub OfferToOpen(ByVal what As String, ByVal f As String)
    If IsMac() Then
        MsgBox what & ": " & f, vbInformation, "Heat Recovery Model"
    ElseIf MsgBox(what & ":" & vbCrLf & f & vbCrLf & vbCrLf & "Open it now?", vbInformation + vbYesNo, "Heat Recovery Model") = vbYes Then
        ThisWorkbook.FollowHyperlink f
    End If
End Sub

' ------------------------------------------------------------------ CAD sheets on Drawings
Private Function SheetRow(ByVal k As Long) As Long
    SheetRow = CLng(Val(CStr(Nm("Dwg_Rows").Offset(k - 1, 0).Value)))
End Function

Private Function SheetCount() As Long
    Dim k As Long
    Do While SheetRow(k + 1) > 0 And k < 60
        k = k + 1
    Loop
    SheetCount = k
End Function

Private Function SheetShown() As Long
    ' The sheet at the top of the window, or 0 above the first one.
    Dim k As Long, topRow As Long
    topRow = ActiveWindow.ScrollRow
    For k = 1 To SheetCount()
        If SheetRow(k) <= topRow + 2 Then SheetShown = k
    Next k
End Function

Private Sub ShowSheet(ByVal k As Long)
    Dim ws As Worksheet, n As Long
    Set ws = ThisWorkbook.Worksheets("Drawings")
    n = SheetCount()
    If k < 1 Then k = 1
    If k > n Then k = n
    ws.Activate
    ws.Cells(SheetRow(k), 2).Select
    ActiveWindow.ScrollRow = SheetRow(k)
    ActiveWindow.ScrollColumn = 1
    Status "Drawing " & k & " of " & n & ": " & CStr(ws.Cells(SheetRow(k), 2).Value)
End Sub

Public Sub NextDrawing()
    ThisWorkbook.Worksheets("Drawings").Activate
    ShowSheet SheetShown() + 1
End Sub

Public Sub PrevDrawing()
    ThisWorkbook.Worksheets("Drawings").Activate
    ShowSheet SheetShown() - 1
End Sub

Public Sub ZoomDrawing()
    ' First press: 200 % to read the small print. Second press: back to the whole sheet.
    Dim k As Long
    ThisWorkbook.Worksheets("Drawings").Activate
    k = SheetShown()
    If ActiveWindow.Zoom < 150 Then
        ActiveWindow.Zoom = 200
    Else
        ActiveWindow.Zoom = 85
    End If
    If k > 0 Then ShowSheet k
End Sub

Public Sub PrintDrawing()
    Dim ws As Worksheet, k As Long, r2 As Long, keep As String, fileName As String, relock As Boolean, msg As String
    Set ws = ThisWorkbook.Worksheets("Drawings")
    ws.Activate
    k = SheetShown()
    If k = 0 Then k = 1
    If k < SheetCount() Then r2 = SheetRow(k + 1) - 2 Else r2 = SheetRow(k) + 48
    fileName = AskFile("Drawing " & CStr(Nm("Dwg_Rows").Offset(k - 1, -1).Value), ".pdf", "PDF file (*.pdf), *.pdf", "Save this drawing as PDF")
    If Len(fileName) = 0 Then Exit Sub
    relock = BeginEdit()
    keep = ws.PageSetup.PrintArea
    On Error GoTo Fail
    ws.PageSetup.PrintArea = "$A$" & SheetRow(k) & ":$H$" & r2
    fileName = SavePDF(ws, fileName)
    ws.PageSetup.PrintArea = keep
    EndEdit relock
    OfferToOpen "Drawing saved", fileName
    Exit Sub
Fail:
    msg = Err.Description
    On Error Resume Next
    ws.PageSetup.PrintArea = keep
    EndEdit relock
    MsgBox "The drawing was not saved: " & msg, vbExclamation, "Print drawing"
End Sub

' ------------------------------------------------------------------ live drawings
Public Sub NextExchanger()
    Dim c As Variant, i As Long, k As Long, relock As Boolean
    c = Array("Amine reboiler", "Inlet gas preheater", "Rich amine preheater", "Rich glycol preheater", "Glycol reboiler")
    k = 0
    For i = 0 To 4
        If CStr(Nm("Sel_GA").Value) = c(i) Then k = i
    Next i
    relock = BeginEdit()
    Nm("Sel_GA").Value = c((k + 1) Mod 5)
    Application.Calculate
    EndEdit relock
    Status CStr(Nm("GA_Status").Value)
End Sub

Public Sub SwitchPipeSizes()
    Dim relock As Boolean
    relock = BeginEdit()
    If CStr(Nm("Sel_Pipe").Value) = "As drawn" Then
        Nm("Sel_Pipe").Value = "Sized for live case"
    Else
        Nm("Sel_Pipe").Value = "As drawn"
    End If
    Application.Calculate
    EndEdit relock
    Status "Pipe and valve sizes: " & Nm("Sel_Pipe").Value & ". Layout checks failing: " & Nm("Layout_Fails").Value
End Sub

Public Sub SwitchLoopBasis()
    Dim relock As Boolean
    relock = BeginEdit()
    If CStr(Nm("Sel_Loop").Value) = "Design values" Then
        Nm("Sel_Loop").Value = "From the layout"
    Else
        Nm("Sel_Loop").Value = "Design values"
    End If
    Application.Calculate
    EndEdit relock
    Status "Loop values: " & Nm("Sel_Loop").Value & ". Pump rated for " & Nm("Loop_Dp").Value & " kPa"
End Sub

' DXF for AutoCAD, release 12 format: every version opens it. Full size, in millimetres.

Private Function DxNum(ByVal x As Double) As String
    Dim t As String
    t = Trim(Str(Round(x, 3)))
    If Left(t, 1) = "." Then t = "0" & t
    If Left(t, 2) = "-." Then t = "-0" & Mid(t, 2)
    DxNum = t
End Function

Private Function DxText(ByVal t As String) As String
    t = Replace(t, ChrW(216), "%%c")
    t = Replace(t, ChrW(176), "%%d")
    t = Replace(t, ChrW(215), "x")
    t = Replace(t, ChrW(178), "2")
    DxText = t
End Function

Private Sub DxG(ByVal code As Long, ByVal v As String)
    Print #dxFile, CStr(code) & vbCrLf & v & vbCrLf;
End Sub

Private Sub DxPoint(ByVal n As Long, ByVal x As Double, ByVal y As Double)
    DxG 10 + n, DxNum(x)
    DxG 20 + n, DxNum(y)
    DxG 30 + n, "0"
End Sub

Private Sub DxLine(ByVal lay As String, ByVal x1 As Double, ByVal y1 As Double, ByVal x2 As Double, ByVal y2 As Double)
    DxG 0, "LINE"
    DxG 8, lay
    DxPoint 0, x1, y1
    DxPoint 1, x2, y2
End Sub

Private Sub DxCircle(ByVal lay As String, ByVal x As Double, ByVal y As Double, ByVal r As Double)
    DxG 0, "CIRCLE"
    DxG 8, lay
    DxPoint 0, x, y
    DxG 40, DxNum(r)
End Sub

Private Sub DxWrite(ByVal lay As String, ByVal x As Double, ByVal y As Double, ByVal h As Double, ByVal t As String, ByVal al As Long, ByVal ang As Double)
    DxG 0, "TEXT"
    DxG 8, lay
    DxPoint 0, x, y
    DxG 40, DxNum(h)
    DxG 1, DxText(t)
    DxG 50, DxNum(ang)
    DxG 7, "HR"
    If al > 0 Then
        DxG 72, CStr(al)
        DxPoint 1, x, y
    End If
End Sub

Private Sub DxHead()
    Dim lay As Variant, col As Variant, i As Long, lt As String
    lay = Array("OUTLINE", "METAL", "TUBES", "BAFFLES", "NOZZLES", "SUPPORTS", "CENTRE", "HIDDEN", "DIMENSIONS", "TEXT")
    col = Array("7", "9", "5", "30", "7", "8", "1", "8", "3", "7")
    DxG 0, "SECTION"
    DxG 2, "HEADER"
    DxG 9, "$ACADVER"
    DxG 1, "AC1009"
    DxG 9, "$LTSCALE"
    DxG 40, "10"
    DxG 0, "ENDSEC"
    DxG 0, "SECTION"
    DxG 2, "TABLES"
    DxG 0, "TABLE"
    DxG 2, "LTYPE"
    DxG 70, "3"
    DxG 0, "LTYPE"
    DxG 2, "CONTINUOUS"
    DxG 70, "0"
    DxG 3, "Solid line"
    DxG 72, "65"
    DxG 73, "0"
    DxG 40, "0"
    DxG 0, "LTYPE"
    DxG 2, "CENTER"
    DxG 70, "0"
    DxG 3, "Center ____ _ ____"
    DxG 72, "65"
    DxG 73, "4"
    DxG 40, "20"
    DxG 49, "12.5"
    DxG 49, "-2.5"
    DxG 49, "2.5"
    DxG 49, "-2.5"
    DxG 0, "LTYPE"
    DxG 2, "HIDDEN"
    DxG 70, "0"
    DxG 3, "Hidden __ __ __"
    DxG 72, "65"
    DxG 73, "2"
    DxG 40, "4.5"
    DxG 49, "3"
    DxG 49, "-1.5"
    DxG 0, "ENDTAB"
    DxG 0, "TABLE"
    DxG 2, "LAYER"
    DxG 70, CStr(UBound(lay) + 2)
    DxG 0, "LAYER"
    DxG 2, "0"
    DxG 70, "0"
    DxG 62, "7"
    DxG 6, "CONTINUOUS"
    For i = 0 To UBound(lay)
        lt = "CONTINUOUS"
        If lay(i) = "CENTRE" Then lt = "CENTER"
        If lay(i) = "HIDDEN" Then lt = "HIDDEN"
        DxG 0, "LAYER"
        DxG 2, CStr(lay(i))
        DxG 70, "0"
        DxG 62, CStr(col(i))
        DxG 6, lt
    Next i
    DxG 0, "ENDTAB"
    DxG 0, "TABLE"
    DxG 2, "STYLE"
    DxG 70, "1"
    DxG 0, "STYLE"
    DxG 2, "HR"
    DxG 70, "0"
    DxG 40, "0"
    DxG 41, "1"
    DxG 50, "0"
    DxG 71, "0"
    DxG 42, "35"
    DxG 3, "arial.ttf"
    DxG 4, ""
    DxG 0, "ENDTAB"
    DxG 0, "ENDSEC"
    DxG 0, "SECTION"
    DxG 2, "ENTITIES"
End Sub

Public Sub ExportDXF()
    Const PARK As Double = -90000
    Dim ws As Worksheet, fileName As String, idx As Variant, pts As Variant, n As Long, i As Long, k As Long, r1 As Long, r2 As Long, rMax As Long
    Dim lay As String, vw As String, kind As String, sz As Double, ang As Double, cx As Long, cy As Long, ox As Double, oy As Double, sc As Double
    Dim x As Double, y As Double, xp As Double, yp As Double, cnt As Long, tag As String, msg As String, h As Double, yCoil As Double
    tag = CStr(Nm("Sel_GA").Value)
    fileName = AskFile("HR live " & tag, ".dxf", "AutoCAD DXF (*.dxf), *.dxf", "Export the live drawing for AutoCAD")
    If Len(fileName) = 0 Then Exit Sub
    On Error GoTo Fail
    Application.Calculate
    Set ws = ThisWorkbook.Worksheets("GA_Data")
    n = CLng(Nm("GA_Count").Value)
    yCoil = -5400 - CDbl(Nm("GA_CoilHeight").Value)
    idx = Nm("GA_Index").Resize(n, 15).Value
    For i = 1 To n
        If CLng(idx(i, 7)) > rMax Then rMax = CLng(idx(i, 7))
    Next i
    pts = ws.Range(ws.Cells(1, 1), ws.Cells(rMax, 29)).Value
    dxFile = FreeFile
    Open fileName For Output As #dxFile
    DxHead
    For i = 1 To n
        lay = CStr(idx(i, 3))
        vw = CStr(idx(i, 4))
        kind = CStr(idx(i, 5))
        r1 = CLng(idx(i, 6))
        r2 = CLng(idx(i, 7))
        sz = Val(DxNum(idx(i, 12)))
        ang = Val(DxNum(idx(i, 13)))
        cx = CLng(idx(i, 14))
        cy = CLng(idx(i, 15))
        ox = 0
        oy = 0
        sc = 1
        If vw = "S" Then
            ox = 700
            oy = -3300
        End If
        If vw = "B" Then
            ox = 3400
            oy = -3300
        End If
        If vw = "W" Then
            oy = yCoil
            sc = CDbl(Nm("GA_CoilScale").Value)
        End If
        If CDbl(pts(r1, cx)) > PARK Or kind = "dots" Then
            Select Case kind
                Case "dots"
                    For k = r1 To r2
                        If CDbl(pts(k, cx)) > PARK Then DxCircle lay, pts(k, cx) / sc + ox, pts(k, cy) / sc + oy, sz
                    Next k
                Case "circle"
                    x = (pts(r1, cx) + pts(r1 + (r2 - r1) / 2, cx)) / 2
                    DxCircle lay, x + ox, pts(r1, cy) + oy, pts(r1, cx) - x
                Case "comb"
                    xp = PARK
                    For k = r1 To r2 Step 3
                        x = pts(k, cx) / sc
                        y = pts(k, cy) / sc
                        If k = r1 Or Abs(x - xp) > 0.001 Or Abs(y - yp) > 0.001 Then DxLine lay, x + ox, y + oy, pts(k + 1, cx) / sc + ox, pts(k + 1, cy) / sc + oy
                        xp = x
                        yp = y
                    Next k
                Case "tag"
                    DxWrite lay, pts(r1, cx) / sc + ox, pts(r1, cy) / sc + oy - 25, 50, CStr(idx(i, 8)), 1, 0
                Case Else
                    For k = r1 To r2 - 1
                        If Abs(pts(k, cx) - pts(k + 1, cx)) > 0.0001 Or Abs(pts(k, cy) - pts(k + 1, cy)) > 0.0001 Then
                            DxLine lay, pts(k, cx) / sc + ox, pts(k, cy) / sc + oy, pts(k + 1, cx) / sc + ox, pts(k + 1, cy) / sc + oy
                        End If
                    Next k
                    If kind = "dim" Then
                        h = 35
                        x = pts(r1 + 4, cx) / sc + ox
                        y = pts(r1 + 4, cy) / sc + oy
                        If ang = 90 Then
                            DxWrite lay, x - 15, y, h, CStr(idx(i, 8)), 1, 90
                        Else
                            DxWrite lay, x, y + 15, h, CStr(idx(i, 8)), 1, 0
                        End If
                    End If
            End Select
            cnt = cnt + 1
        End If
    Next i
    DxWrite "TEXT", 0, 1700, 90, "SECTIONAL ELEVATION   " & CStr(Nm("GA_Status").Value), 0, 0
    DxWrite "TEXT", 700, -4350, 70, "SECTION A-A", 1, 0
    DxWrite "TEXT", 3400, -4650, 70, "VIEW ON THE BONNET END", 1, 0
    DxWrite "TEXT", 0, yCoil - 450, 90, "WHRU EXHAUST COIL, GAS INLET FACE AND SIDE VIEW", 0, 0
    DxWrite "TEXT", 5200, -2700, 90, "UNIVERSITY OF WATERLOO   CHE 482 Individual Project", 0, 0
    DxWrite "TEXT", 5200, -2880, 70, "Heat Recovery Retrofit, Sour-Gas Plant", 0, 0
    DxWrite "TEXT", 5200, -3040, 70, tag & ", case " & CStr(Nm("Live_Case_Name").Value), 0, 0
    DxWrite "TEXT", 5200, -3200, 50, "Drawn by T. van den Heuvel, " & Format(Now, "d mmm yyyy") & ". Full size, millimetres.", 0, 0
    DxWrite "TEXT", 5200, -3330, 50, "PRELIMINARY. NOT FOR FABRICATION.", 0, 0
    DxG 0, "ENDSEC"
    DxG 0, "EOF"
    Close #dxFile
    MsgBox "Saved for AutoCAD: " & fileName & vbCrLf & cnt & " parts, full size in millimetres. Open it with File > Open, then ZOOM EXTENTS.", vbInformation, "Export DXF"
    Exit Sub
Fail:
    msg = Err.Description
    On Error Resume Next
    Close #dxFile
    MsgBox "The drawing was not saved: " & msg, vbExclamation, "Export DXF"
End Sub

Public Sub ExportLineList()
    Dim ws As Worksheet, fileName As String, r As Long, f As Integer, t As String, k As Long, no As String, msg As String, c As Variant
    fileName = AskFile("HR line list", ".csv", "CSV file (*.csv), *.csv", "Export the line list")
    If Len(fileName) = 0 Then Exit Sub
    On Error GoTo Fail
    Set ws = ThisWorkbook.Worksheets("Piping")
    c = Array(4, 5, 6, 7, 16, 17, 19, 22, 23, 26, 27, 28, 29, 31)
    f = FreeFile
    Open fileName For Output As #f
    Print #f, "Line,Service,NPS,Schedule,Bore mm,Length m,Flow kg/s,Density kg/m3,Velocity m/s,Loss kPa,Momentum Pa,Volume m3,Steel kg,Wall mm,Wall needed mm,Insulation mm" & vbCrLf;
    r = Nm("Line_First").Row
    Do While Mid(CStr(ws.Cells(r, 2).Value), 3, 2) = "-1"
        t = CStr(ws.Cells(r, 2).Value)
        no = Left(t, InStr(t, "  ") - 1)
        t = no & ",""" & Mid(t, Len(no) + 3) & """"
        For k = 0 To UBound(c)
            If c(k) = 5 Then
                t = t & "," & CStr(ws.Cells(r, 5).Value)
            Else
                t = t & "," & DxNum(ws.Cells(r, c(k)).Value)
            End If
        Next k
        Print #f, t & vbCrLf;
        r = r + 1
    Loop
    Close #f
    MsgBox "Line list saved: " & fileName, vbInformation, "Export line list"
    Exit Sub
Fail:
    msg = Err.Description
    On Error Resume Next
    Close #f
    MsgBox "The line list was not saved: " & msg, vbExclamation, "Export line list"
End Sub

' ------------------------------------------------------------------ sweep
Public Sub RunSweep()
    Dim n As Long, i As Long, j As Long, k As Long, m As Long, lo As Double, hi As Double, x As Double, relock As Boolean, src As Variant, v As Variant, outp As Range, msg As String
    n = CLng(Val(CStr(Nm("Swp_N").Value)))
    If n < 3 Then n = 3
    If n > 15 Then n = 15
    m = 0
    For k = 1 To 30
        If CStr(Nm("Swp_List").Offset(k - 1, 0).Value) = CStr(Nm("Swp_Driver").Value) Then m = k
    Next k
    If m = 0 Then
        MsgBox "Pick a driver from the list on Sweep first.", vbExclamation, "Run sweep"
        Exit Sub
    End If
    lo = Nm("Swp_From").Value
    hi = Nm("Swp_To").Value
    src = Array("Out_FH_A", "Out_FH_S2", "Out_Q_Oil", "Out_Capex_S2", "Out_NPV_S2", "Out_IRR_S2", "Out_PB_S2", "Recommended", "Out_E1n", "Out_E1sid", "Out_Coil", "Out_Oil", "Out_LoopDp", "Out_OilVol", "Layout_Fails", "Checks_Failing")
    Set outp = Nm("Swp_Out")
    relock = BeginEdit()
    On Error GoTo Fail
    FastMode True
    ClearOverrides
    outp.Resize(15, 17).ClearContents
    Nm("Swp_On").Value = m
    For i = 0 To n - 1
        x = lo + (hi - lo) * i / (n - 1)
        Status "Redesigning the plant, point " & (i + 1) & " of " & n
        Nm("Swp_Value").Value = x
        Application.Calculate
        outp.Offset(i, 0).Value = x
        For j = 0 To UBound(src)
            v = Nm(CStr(src(j))).Value
            If src(j) = "Out_Capex_S2" Or src(j) = "Out_NPV_S2" Then v = v / 1000000
            outp.Offset(i, j + 1).Value = v
        Next j
    Next i
    Nm("Swp_Stamp").Value = CStr(Nm("Swp_Driver").Value) & ", case " & CStr(Nm("Live_Case_Name").Value) & ", " & Format(Now, "yyyy-mm-dd hh:nn")
    ClearOverrides
    FastMode False
    Application.Calculate
    EndEdit relock
    ThisWorkbook.Worksheets("Sweep").Activate
    MsgBox n & " designs run. The live case is back as it was.", vbInformation, "Run sweep"
    Exit Sub
Fail:
    msg = Err.Description
    ClearOverrides
    FastMode False
    EndEdit relock
    MsgBox "The sweep stopped: " & msg, vbExclamation, "Run sweep"
End Sub
