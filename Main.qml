import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: win
    visible: true
    width: 1160; height: 820
    minimumWidth: 910; minimumHeight: 630
    title: "Claude Coding Agent"
    color: "#101119"
    font.pixelSize: 14
    readonly property color ink: "#f0f3fa"
    readonly property color muted: "#b2b4ca"
    readonly property color accent: "#bba6ff"
    readonly property color edge: "#34364b"
    readonly property color panel: "#1a1c29"
    readonly property color field: "#11131e"
    readonly property color mint: "#75e1c1"
    palette.window: panel
    palette.base: field
    palette.windowText: ink
    palette.text: ink
    palette.button: "#303249"
    palette.buttonText: ink
    palette.highlight: "#524381"
    palette.highlightedText: "white"
    palette.placeholderText: "#8593a9"
    property var initial: bridge ? bridge.defaults() : ({})
    property string phase: "offline"
    readonly property bool online: phase === "online"
    readonly property bool locked: phase !== "offline"
    property string spending: "—"
    property string deadline: "Off"
    property var addresses: ["parent"]
    property var activity: ({})
    property var previews: ({})
    property bool followTail: true
    property string connectedModel: ""
    property string currentId: ""
    property string saveStatus: ""
    Shortcut {
        sequences: [StandardKey.Find]
        enabled: !picker.visible
        onActivated: picker.show(session.text.trim())
    }
    function appendEntry(kind, target, body) {
        var atEnd = followTail || transcript.atYEnd
        entries.append({kindName:kind, recipient:target || "parent", bodyText:body,
                           clock:Qt.formatTime(new Date(), "hh:mm:ss")})
        if (atEnd) Qt.callLater(function(){ transcript.positionViewAtEnd() })
    }
    function submit() {
        var msg = draft.text.trim()
        if (!msg || !online) return
        bridge.send(destination.currentText || "parent", msg)
        draft.clear()
    }
    Connections {
        target: bridge
        function onFound(token, hit) {
            if (picker.visible && token === picker.generation) results.append(hit)
        }
        function onFinished(token, status) {
            if (token !== picker.generation) return
            picker.searching = false
            picker.status = status
        }
        function onUpdate(kind, target, text) {
            if (kind === "state") {
                phase = text
                if (phase === "starting") {entries.clear(); currentId = ""; saveStatus = ""; spending = "—"; followTail = true}
                if (phase === "offline") {
                    connectedModel = ""
                    wakeSwitch.checked = false
                    activity = {}
                    previews = {}
                    deadline = "Off"
                }
            } else if (kind === "targets") {
                var recipient = destination.currentText
                addresses = JSON.parse(text)
                destination.currentIndex = Math.max(0, addresses.indexOf(recipient))
            } else if (kind === "saved") {
                if (target === "parent") saveStatus = text
            } else if (kind === "model") { connectedModel = text
            } else if (kind === "children") { childList.text = text
            } else if (kind === "sid") {
                currentId = text
                session.text = text
            } else if (kind === "cost") spending = text
            else if (kind === "timer") {
                deadline = text
                if (text === "Off") wakeSwitch.checked = false
            } else if (kind === "partial") {
                var updated = Object.assign({}, previews)
                if (text) updated[target] = text
                else delete updated[target]
                previews = updated
                if (followTail) Qt.callLater(function(){ transcript.positionViewAtEnd() })
            }
            else if (kind === "busy") {
                var copy = Object.assign({}, activity)
                copy[target] = text
                activity = copy
            } else appendEntry(kind, target, text)
        }
    }
    ListModel { id: entries }
    component Hint: Label {
        color: win.muted
        font.pixelSize: 12
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        Layout.fillWidth: true
    }
    component Section: Label {
        color: win.accent
        font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.3
        Layout.topMargin: 8
    }
    component Entry: TextField {
        id: entry
        Layout.fillWidth: true
        Layout.preferredWidth: 100
        Layout.preferredHeight: 36
        color: win.ink
        leftPadding: 10; rightPadding: 9
        font.pixelSize: 13
        selectByMouse: true
        background: Rectangle {
            radius: 6; color: win.field
            border.color: entry.activeFocus ? win.accent : win.edge
        }
    }
    component Choice: ComboBox {
        id: choice
        implicitHeight: 36
        font.pixelSize: 13
        leftPadding: 11; rightPadding: 27
        background: Rectangle {
            radius: 7; color: win.field
            border.color: choice.activeFocus ? win.accent : win.edge
        }
        contentItem: Label {
            text: choice.displayText; color: win.ink
            verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
        }
        indicator: Label {
            text: "⌄"; color: win.accent; font.pixelSize: 17
            x: choice.width - 22; y: (choice.height - height) / 2 - 3
        }
    }
    component Tick: CheckBox {
        id: tick
        indicator: Rectangle {
            implicitWidth: 16; implicitHeight: 16; radius: 5
            y: (tick.height - height) / 2
            color: tick.checked ? win.accent : win.field
            border.color: tick.activeFocus || tick.checked ? win.accent : "#60647e"
            Label {
                anchors.centerIn: parent; visible: tick.checked
                text: "✓"; color: "#18132a"; font.bold: true; font.pixelSize: 12
            }
        }
        spacing: 8
    }
    component Action: Button {
        id: action
        property bool primary: false
        property bool danger: false
        implicitHeight: 36
        implicitWidth: Math.max(72, contentItem.implicitWidth + 26)
        opacity: enabled ? 1 : 0.46
        hoverEnabled: true
        contentItem: Label {
            text: action.text; font.pixelSize: 13; font.bold: true
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: action.primary ? "#1a1232" : action.danger ? "#ffaaa6" : win.ink
        }
        background: Rectangle {
            radius: 7
            color: action.primary ? (action.hovered ? "#d3c5ff" : win.accent)
                : action.hovered ? "#424560" : "#303249"
            opacity: action.down ? 0.72 : 1
        }
    }
    component Rule: Rectangle {
        color: win.edge; implicitHeight: 1; Layout.fillWidth: true
    }
    component BoxArea: ScrollView {
        id: holder
        property alias text: edit.text
        property alias placeholderText: edit.placeholderText
        Layout.fillWidth: true
        Layout.preferredWidth: 100; Layout.preferredHeight: 74
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        background: Rectangle {
            radius: 6; color: win.field
            border.color: edit.activeFocus ? win.accent : win.edge
        }
        TextArea {
            id: edit
            padding: 10; rightPadding: 16; font.pixelSize: 13
            color: win.ink; wrapMode: TextEdit.Wrap; selectByMouse: true
            background: null
        }
    }
    header: Rectangle {
        color: "#161721"; height: 66
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 22; anchors.rightMargin: 22; spacing: 13
            Rectangle {
                width: 32; height: 32; radius: 9; color: win.accent
                Label { anchors.centerIn: parent; text: ">_"; font.bold: true; color: "#22183f"; font.pixelSize: 17 }
            }
            Label { text: "Claude Coding Agent"; color: win.ink; font.pixelSize: 18; font.bold: true }
            Rectangle {
                implicitWidth: connectionBadge.width + 25; implicitHeight: 26; radius: 13
                color: online ? "#173630" : win.panel
                Row {
                    id: connectionBadge; anchors.centerIn: parent; spacing: 7
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 4; color: online ? win.mint : locked ? "#eec374" : win.muted }
                    Label { text: phase; color: online ? win.mint : win.muted; font.pixelSize: 12 }
                }
            }
            Item { Layout.fillWidth: true }
            Label { text: "Estimated cost incl. history"; color: win.muted; font.pixelSize: 12 }
            Label { text: spending; color: win.ink; font.bold: true; font.pixelSize: 15 }
            Action {
                id: connectButton
                text: locked ? "Disconnect" : "Connect"
                primary: !locked; danger: locked
                onClicked: {
                    if (locked) { bridge.stop(); return }
                    currentId = session.text.trim()
                    bridge.start({cwd: folder.text.trim(), sid: currentId,
                        overrideWorkspace: overrideWorkspace.checked,
                        model: modelName.text.trim(), workspace: workspace.text.trim(),
                        key: apiKey.text.trim(), remember: rememberKey.checked,
                        childMode: childMode.modes[childMode.currentIndex],
                        automatic: bypass.checked, children: childList.text.trim(),
                        interval: Number(period.text), budget: Number(budget.text),
                        prompt: wakePrompt.text.trim()})
                }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.edge }
    }
    RowLayout {
        anchors.fill: parent; spacing: 0
        Rectangle {
            color: win.panel; Layout.preferredWidth: 332; Layout.fillHeight: true
            ScrollView {
                id: sidebar
                anchors.fill: parent; clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout {
                    width: sidebar.availableWidth - 40; x: 18
                    spacing: 7
                    Item { implicitHeight: 5 }
                    Section { text: "SESSION" }
                    Hint { text: "Project directory" }
                    Entry { id: folder; text: initial.cwd || ""; readOnly: locked }
                    RowLayout {
                        Layout.fillWidth: true
                        Hint { text: "Parent session" }
                        Action {
                            text: "Browse"; implicitHeight: 29; enabled: !locked
                            onClicked: picker.show("")
                        }
                    }
                    Entry { id: session; text: initial.sid || ""; placeholderText: "Leave blank for a new session"; readOnly: locked }
                    Action {
                        text: "Open in Desktop  ↗"; implicitHeight: 30; Layout.fillWidth: true
                        visible: !locked && session.text.trim().length > 0
                        onClicked: bridge.desktop(folder.text.trim(), session.text.trim())
                    }
                    Hint { text: "Model override  ·  optional" }
                    Entry {
                        id: modelName; readOnly: locked
                        placeholderText: connectedModel || (session.text.trim() ? "Use session model" : "Use Claude default")
                    }
                    Connections {
                        target: session
                        function onTextChanged() { if (!locked) { modelName.clear(); saveStatus = ""; currentId = "" } }
                    }
                    Hint { text: "Child sessions" }
                    Choice {
                        id: childMode
                        Layout.fillWidth: true
                        enabled: !locked
                        readonly property var modes: ["auto", "off", "custom"]
                        model: ["Automatic", "Off", "Link manually"]
                        currentIndex: Math.max(0, modes.indexOf(initial.childMode))
                    }
                    Hint {
                        text: childMode.currentIndex === 0
                            ? "Message the parent. It can start review and tests sessions as needed. Each has its own budget."
                            : childMode.currentIndex === 1
                            ? "Only the parent connects."
                            : "One per line. Use name|new or name|session ID. Append |/absolute/path for another folder. Each has its own budget."
                    }
                    BoxArea {
                        id: childList; enabled: !locked
                        visible: childMode.currentIndex === 2
                        text: initial.children || ""
                        placeholderText: "review|new\ntests|new"
                    }
                    Rule { Layout.topMargin: 7 }
                    RowLayout {
                        Layout.fillWidth: true
                        Section { text: "ANTHROPIC API"; Layout.topMargin: 0 }
                        Item { Layout.fillWidth: true }
                        Button {
                            flat: true; text: "API credits ↗"; implicitHeight: 26
                            onClicked: Qt.openUrlExternally("https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans")
                            contentItem: Label { text: parent.text; color: win.mint; font.pixelSize: 12 }
                        }
                    }
                    Tick {
                        id: overrideWorkspace; text: "Override API workspace"
                        enabled: !locked; checked: initial.overrideWorkspace === true
                        font.pixelSize: 13; padding: 0
                    }
                    Entry {
                        id: workspace; visible: overrideWorkspace.checked
                        text: initial.workspace || ""; placeholderText: "wrkspc_…"; readOnly: locked
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Entry {
                            id: apiKey; echoMode: TextInput.Password; readOnly: locked
                            placeholderText: "API key or environment"
                            inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                        }
                        Action { text: "Load saved"; enabled: !locked; onClicked: apiKey.text = bridge.cachedKey() }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Tick {
                        id: rememberKey; text: "Save key in system keyring"
                        enabled: !locked; font.pixelSize: 13; padding: 0
                        Layout.fillWidth: true
                        }
                        Action {
                            text: "Forget"; enabled: !locked; implicitHeight: 29
                            onClicked: {bridge.forgetKey(); apiKey.clear(); rememberKey.checked = false}
                        }
                    }
                    Tick {
                        id: bypass; text: "Auto-approve tool calls"
                        checked: initial.automatic === true
                        enabled: !locked; font.pixelSize: 13; padding: 0
                    }
                    Hint {
                        visible: bypass.checked; color: "#ffc38a"
                        text: "Agents can run shell commands, delete files and deploy changes without asking."
                    }
                    Rule { Layout.topMargin: 7 }
                    Section { text: "AUTOMATION" }
                    RowLayout {
                        Layout.fillWidth: true
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 5
                            Hint { text: "Interval (minutes)" }
                            Entry { id: period; text: String(initial.interval); readOnly: locked; inputMethodHints: Qt.ImhDigitsOnly }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 5
                            Hint { text: "USD / session" }
                            Entry { id: budget; text: String(initial.budget); readOnly: locked; inputMethodHints: Qt.ImhFormattedNumbersOnly }
                        }
                    }
                    Hint { text: "Parent wake-up prompt" }
                    BoxArea { id: wakePrompt; enabled: !locked; text: initial.prompt || ""; Layout.preferredHeight: 94 }
                    Hint { text: "Local spending estimates can lag. Check your actual balance and limits in Claude Console." }
                    Item { implicitHeight: 22 }
                }
            }
        }
        Rectangle { color: win.edge; Layout.fillHeight: true; implicitWidth: 1 }
        ColumnLayout {
            Layout.fillHeight: true; Layout.fillWidth: true; spacing: 0
            RowLayout {
                Layout.fillWidth: true; Layout.margins: 18; spacing: 14
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    RowLayout {
                        Label { text: "Conversation"; color: win.ink; font.bold: true; font.pixelSize: 18 }
                        Hint {
                            text: saveStatus; color: saveStatus === "Saved locally" ? win.mint : win.muted
                            elide: Text.ElideRight; maximumLineCount: 1
                        }
                    }
                    Hint { text: currentId || session.text || "New parent session"; elide: Text.ElideMiddle; maximumLineCount: 1 }
                }
                Action {
                    text: "Search history"; implicitHeight: 32
                    onClicked: picker.show(session.text.trim())
                }
                ColumnLayout {
                    spacing: 1; Layout.maximumWidth: 150
                    Switch {
                        id: wakeSwitch; text: "Auto wake"; enabled: online; padding: 0
                        indicator: Rectangle {
                            implicitWidth: 34; implicitHeight: 19; radius: 10
                            y: (wakeSwitch.height - height) / 2
                            color: wakeSwitch.checked ? win.mint : "#404359"
                            Rectangle {
                                width: 13; height: 13; radius: 7; y: 3
                                x: wakeSwitch.checked ? 18 : 3; color: wakeSwitch.checked ? win.field : win.ink
                            }
                        }
                        onClicked: bridge.wake(checked)
                    }
                    Hint { text: deadline; color: wakeSwitch.checked ? win.accent : win.muted }
                }
            }
            Rule {}
            Item {
                Layout.fillHeight: true; Layout.fillWidth: true
                ColumnLayout {
                    anchors.centerIn: parent; visible: entries.count === 0
                    width: Math.min(360,parent.width-60); spacing: 10
                    Label { text: online ? "Ready for your first message" : "Connect a session"; font.bold: true; font.pixelSize: 21; color: win.ink; Layout.alignment: Qt.AlignHCenter }
                    Hint {
                        text: online ? "Send your task to the parent. Turn on Auto wake to check in with the parent on a schedule." : "Choose a local Claude session or leave its ID blank to start a new one."
                        horizontalAlignment: Text.AlignHCenter; lineHeight: 1.35; font.pixelSize: 14
                    }
                }
                ListView {
                    id: transcript
                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16; clip: true; model: entries; spacing: 9
                    header: Item { height: 15 }
                    footer: Column {
                        width: transcript.width
                        spacing: 4
                        Repeater {
                            model: Object.keys(win.previews)
                            delegate: Column {
                                x: 32; width: transcript.width-64; spacing: 6
                                Label { text: modelData + "  ·  writing"; color: win.accent; font.pixelSize: 12 }
                                TextEdit {
                                    width: parent.width; text: win.previews[modelData] || ""
                                    color: win.ink; readOnly: true; selectByMouse: true
                                    wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
                                }
                            }
                        }
                        Item { height: 7 }
                    }
                    ScrollBar.vertical: ScrollBar {}
                    onMovementEnded: followTail = atYEnd
                    onAtYEndChanged: if (atYEnd) followTail = true
                    delegate: Rectangle {
                        id: bubble
                        property bool small: kindName === "tool" || kindName === "log"
                        width: transcript.width; height: messageCol.implicitHeight + (small ? 12 : 26)
                        color: kindName === "user" ? "#292441" : kindName === "error" ? "#381f28" : small ? "transparent" : win.panel
                        radius: 12
                        border.color: kindName === "user" ? "#493e71" : "transparent"
                        ColumnLayout {
                            id: messageCol
                            x: 14; y: bubble.small ? 6 : 13; width: parent.width-28; spacing: 5
                            RowLayout {
                                Layout.fillWidth: true
                                Label {
                                    text: kindName === "user" ? "You  →  " + recipient : kindName === "assistant" ? recipient.charAt(0).toUpperCase() + recipient.slice(1) : recipient + "  ·  " + kindName
                                    color: kindName === "error" ? "#ffaaa6" : bubble.small ? win.muted : kindName === "user" ? win.accent : recipient === "parent" ? win.mint : "#ffc58e"
                                    font.pixelSize: 12; font.bold: true; textFormat: Text.PlainText
                                    elide: Text.ElideRight; Layout.fillWidth: true
                                }
                                Label { text: clock; font.pixelSize: 11; color: win.muted }
                            }
                            TextEdit {
                                Layout.fillWidth: true; Layout.preferredWidth: 1
                                text: bodyText; color: bubble.small ? win.muted : win.ink
                                textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; readOnly: true
                                selectByMouse: true; font.pixelSize: bubble.small ? 13 : 15
                            }
                        }
                    }
                }
                Action {
                    anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottomMargin: 10; visible: !transcript.atYEnd && entries.count > 0
                    text: "Latest ↓"; onClicked: {followTail = true; transcript.positionViewAtEnd()}
                }
            }
            Rectangle {
                Layout.fillWidth: true; Layout.margins: 16; Layout.topMargin: 6
                implicitHeight: composer.implicitHeight + 24; color: win.panel
                radius: 12; border.color: draft.activeFocus ? "#9380da" : win.edge
                ColumnLayout {
                    id: composer; x: 12; y: 12; width: parent.width-24; spacing: 9
                    RowLayout {
                        Layout.fillWidth: true
                        Label { text: "To"; color: win.muted; font.pixelSize: 13 }
                        Choice { id: destination; model: addresses; Layout.preferredWidth: 150; implicitHeight: 32 }
                        Hint { text: activity[destination.currentText] || (online ? "Ready" : "Disconnected"); elide: Text.ElideRight; maximumLineCount: 1 }
                        Action { text: "Interrupt"; danger: true; enabled: online; onClicked: bridge.interrupt(destination.currentText) }
                    }
                    ScrollView {
                        Layout.fillWidth: true; Layout.preferredWidth: 1
                        Layout.preferredHeight: Math.min(170, Math.max(68, draft.contentHeight+16))
                        clip: true; ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        TextArea {
                            id: draft; selectByMouse: true; wrapMode: TextEdit.Wrap; color: win.ink
                            placeholderText: "Message " + (destination.currentText || "parent") + "…"; background: null; font.pixelSize: 15
                            Keys.onPressed: function(event) {
                                if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && !(event.modifiers & Qt.ShiftModifier)) {
                                    win.submit(); event.accepted = true
                                }
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Hint { text: "Enter to send   ·   Shift + Enter for a new line" }
                        Action { text: "Send  ↑"; primary: true; enabled: online && draft.text.trim().length > 0; onClicked: win.submit() }
                    }
                }
            }
        }
    }
    ListModel { id: results }
    Dialog {
        id: picker; modal: true
        property string scopeId: ""
        property int generation: 0
        property string status: ""
        property bool searching: false
        property string detail: ""
        title: scopeId ? "Search saved messages" : "Browse project sessions"
        width: Math.min(win.width - 80, 740); height: Math.min(win.height-90, 590)
        anchors.centerIn: parent; standardButtons: Dialog.Close
        function show(sid) {
            scopeId = sid
            query.clear()
            open()
            restart(1)
            query.forceActiveFocus()
        }
        function restart(delay) {
            generation++
            bridge.cancelSearch()
            results.clear()
            detail = ""
            searching = true
            status = ""
            debounce.interval = delay
            debounce.restart()
        }
        onClosed: { generation++; debounce.stop(); bridge.cancelSearch(); results.clear(); detail = "" }
        Timer {
            id: debounce
            onTriggered: bridge.search(folder.text.trim(), query.text, picker.scopeId, picker.generation)
        }
        contentItem: ColumnLayout {
            spacing: 10
            RowLayout {
                Entry {
                    id: query; objectName: "historyQuery"
                    placeholderText: picker.scopeId ? "Search saved messages…" : "Search by title, session ID or message…"
                    onTextEdited: picker.restart(300)
                    onAccepted: picker.restart(1)
                }
                Action {
                    text: picker.scopeId ? "All sessions" : "Parent only"
                    visible: session.text.trim().length > 0
                    onClicked: { picker.scopeId = picker.scopeId ? "" : session.text.trim(); picker.restart(1) }
                }
            }
            Hint {
                text: picker.status || (picker.searching ? "Searching…  " + results.count :
                    results.count ? results.count + (picker.scopeId ? " messages" : " sessions") :
                    query.text.trim() ? "No matches found" : "No saved history found")
                visible: !picker.detail
            }
            ListView {
                id: past; objectName: "historyResults"
                visible: !picker.detail
                Layout.fillWidth: true; Layout.fillHeight: true
                clip: true; spacing: 5; model: results; ScrollBar.vertical: ScrollBar {}
                delegate: ItemDelegate {
                    width: past.width - 12; implicitHeight: summary.implicitHeight + 22
                    background: Rectangle { radius: 8; color: parent.hovered ? "#303249" : win.panel }
                    contentItem: ColumnLayout {
                        id: summary; spacing: 4
                        Label {
                            text: model.title; textFormat: Text.PlainText; color: win.ink
                            Layout.fillWidth: true; elide: Text.ElideRight; font.bold: true
                        }
                        Hint { text: model.id; visible: !picker.scopeId; color: win.accent }
                        Hint { text: model.snippet; visible: !!text; maximumLineCount: 2; elide: Text.ElideRight }
                    }
                    onClicked: {
                        if (picker.scopeId) {
                            picker.detail = model.body
                            Qt.callLater(function() {
                                var term = query.text.trim().toLowerCase()
                                var pos = picker.detail.toLowerCase().indexOf(term)
                                detailText.cursorPosition = Math.max(0, pos)
                                if (term && pos >= 0) detailText.select(pos, pos + term.length)
                            })
                        } else if (locked) {
                            picker.scopeId = model.id
                            picker.restart(1)
                        } else {
                            session.text = model.id
                            picker.close()
                        }
                    }
                }
            }
            Action { visible: !!picker.detail; text: "← Results"; onClicked: picker.detail = "" }
            ScrollView {
                Layout.fillWidth: true; Layout.fillHeight: true; visible: !!picker.detail; clip: true
                TextArea {
                    id: detailText; persistentSelection: true; text: picker.detail; textFormat: TextEdit.PlainText
                    readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; color: win.ink
                }
            }
        }
    }
}
