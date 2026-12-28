import QtQuick
import QtQuick.Controls

Input {
    id: field
    property bool administrator: true
    property bool capsLikely: false
    // Allow the field to retain excess input so a prefix cannot pass validation.
    maximumLength: administrator ? 1024 : 256
    readonly property bool tooLong: administrator && exceedsLimit(text)
    readonly property string warning: tooLong
        ? "This password exceeds the 256-byte limit. Nothing was sent."
        : capsLikely && administrator ? "Caps Lock may be on. Check your typing." : ""
    function exceedsLimit(value) {
        let bytes = 0
        for (const letter of value) {
            const n = letter.codePointAt(0)
            bytes += n < 128 ? 1 : n < 2048 ? 2 : n < 65536 ? 3 : 4
            if (bytes > 256) return true
        }
        return false
    }

    // Qt does not expose a portable lock-state flag. Check letter case against Shift.
    Keys.onPressed: event => {
        event.accepted = false
        if (!administrator || event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) return
        if (event.key === Qt.Key_CapsLock && !event.isAutoRepeat)
            capsLikely = !capsLikely
        else if (/^[a-zA-Z]$/.test(event.text))
            capsLikely = (event.text === event.text.toUpperCase()) !== !!(event.modifiers & Qt.ShiftModifier)
    }
    onActiveFocusChanged: if (!activeFocus) capsLikely = false
    onAdministratorChanged: capsLikely = false
    rightPadding: administrator ? eye.width + 8 : leftPadding

    // Keep the actual editor masked, including clipboard and accessibility behavior.
    readonly property bool revealing: eye.pressed && eye.enabled && eye.visible && Window.active
    Text {
        anchors.fill: parent
        anchors.topMargin: 3
        anchors.bottomMargin: 3
        anchors.leftMargin: field.leftPadding
        anchors.rightMargin: field.rightPadding
        visible: field.revealing
        text: visible ? field.text : ""
        textFormat: Text.PlainText
        Accessible.ignored: true
        font: field.font
        color: field.theme.ink
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideLeft
        Rectangle { anchors.fill: parent; z: -1; color: field.theme.surface }
    }
    ToolButton {
        id: eye
        objectName: field.objectName + "Eye"
        visible: field.administrator
        enabled: field.text.length > 0
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: field.theme.controlHeight
        height: parent.height
        focusPolicy: Qt.TabFocus
        Accessible.name: "Hold to show administrator password"
        ToolTip.text: Accessible.name
        ToolTip.visible: hovered && !pressed
        ToolTip.delay: 500
        background: Rectangle {
            anchors.margins: 3
            anchors.fill: parent
            radius: field.theme.radius
            color: eye.down ? field.theme.tint : eye.hovered ? field.theme.subtle : field.theme.surface
            border.color: eye.activeFocus ? field.theme.accent : "transparent"
        }
        contentItem: Canvas {
            readonly property color ink: eye.enabled ? field.theme.ink : field.theme.muted
            onInkChanged: requestPaint()
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                ctx.translate(width / 2, height / 2)
                ctx.strokeStyle = ink
                ctx.lineWidth = 1.7
                ctx.beginPath()
                ctx.moveTo(-10, 0)
                ctx.quadraticCurveTo(0, -13, 10, 0)
                ctx.quadraticCurveTo(0, 13, -10, 0)
                ctx.stroke()
                ctx.beginPath()
                ctx.arc(0, 0, 3, 0, Math.PI * 2)
                ctx.stroke()
            }
        }
    }
}
