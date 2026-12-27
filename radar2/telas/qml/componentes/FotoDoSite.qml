import QtQuick

// Fotografa o site inteiro. Fica atras da tela, abre na largura pedida, cresce ate a altura da pagina e guarda o PNG.
SiteNoEditor {
    id: foto
    required property int largura
    required property string destino
    property int alturaMaxima: 12000
    property real escala: 1          // 2: mesmo desenho, com o dobro de pontos (a imagem da conversa)
    property bool cortada: false
    signal pronta()
    signal falhou()
    zoomFactor: escala; width: largura * escala; height: Math.min(800, alturaMaxima) * escala; z: -1; enabled: false
    onCaiu: falhou()
    onCarregou: runJavaScript("document.documentElement.scrollHeight", altura => {
        if (!(altura > 0)) { falhou(); return }
        foto.cortada = altura > alturaMaxima
        foto.height = Math.min(Math.ceil(altura), alturaMaxima) * escala
        espera.start()
    })
    // Crescer pode mudar a altura da pagina: mede de novo antes de fotografar.
    Timer { id: espera; interval: 500; onTriggered: foto.runJavaScript("document.documentElement.scrollHeight", altura => { foto.cortada = altura > foto.alturaMaxima; foto.height = Math.min(Math.max(foto.height / foto.escala, Math.ceil(altura)), foto.alturaMaxima) * foto.escala; clique.start() }) }
    Timer { id: clique; interval: 250; onTriggered: if (!foto.grabToImage(r => r.saveToFile(foto.destino) ? foto.pronta() : foto.falhou())) foto.falhou() }
    Timer { interval: 20000; running: true; onTriggered: foto.falhou() }
}
