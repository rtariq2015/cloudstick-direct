import QtQuick
Item {
    id: root
    property string kind: "Overview"
    property bool dark: false
    property color stroke: "#242424"
    implicitWidth: 22; implicitHeight: 22
    readonly property var names: ({Home:"home",Overview:"overview",Devices:"devices",Installation:"installation",Files:"files",Document:"document",Backup:"backup",Diagnostics:"diagnostics",Updates:"updates",Settings:"settings",Services:"services",collapse:"collapse",CPU:"cpu",RAM:"devices",Temperature:"temperature","Root disk":"disk",history:"diagnostics"})
    Image {
        anchors.fill: parent; visible: root.kind !== "Terminal"
        sourceSize.width: Math.ceil(width * 2)
        sourceSize.height: Math.ceil(height * 2)
        source: "icons/" + (root.names[root.kind] || "installation") + (root.dark || String(root.stroke) === "#ffffff" ? "-dark.svg" : "-light.svg")
        fillMode: Image.PreserveAspectFit; smooth: true
    }
    Canvas {
        id: terminalCanvas
        anchors.fill: parent; visible: root.kind === "Terminal"
        onPaint: { var c = getContext("2d"); c.reset(); c.scale(width/24,height/24); c.strokeStyle=root.stroke; c.lineWidth=1.6; c.lineCap="round"; c.lineJoin="round"; c.beginPath(); c.moveTo(4,6);c.lineTo(10,12);c.lineTo(4,18);c.moveTo(12,18);c.lineTo(20,18);c.stroke() }
        Connections { target: root; function onStrokeChanged() { terminalCanvas.requestPaint() } }
    }
}
