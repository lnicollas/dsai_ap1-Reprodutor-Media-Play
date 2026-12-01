"""Texts shown inside the player component, translated on the server."""

from core.i18n import t


def player_labels():
    """Portuguese text -> current language, for every string the component shows."""
    return {
        "Selecione uma faixa na biblioteca": t("Selecione uma faixa na biblioteca"),
        "Reprodutor de áudio": t("Reprodutor de áudio"), "Anterior": t("Anterior"), "Parar": t("Parar"),
        "Próxima": t("Próxima"), "Aleatório": t("Aleatório"), "Repetir": t("Repetir"),
        "Desligado": t("Desligado"), "Todas": t("Todas"), "Uma": t("Uma"), "Pronto": t("Pronto"),
        "Tempo estimado restante da fila": t("Tempo estimado restante da fila"), "Letra": t("Letra"),
        "Tempo estimado da fila: {time} (sem repetições)": t("Tempo estimado da fila: {time} (sem repetições)"),
        "Clique em Play no controle de áudio para iniciar.": t("Clique em Play no controle de áudio para iniciar."),
        "Fim da fila": t("Fim da fila"), "Parado": t("Parado"), "Reproduzindo": t("Reproduzindo"),
        "Pausado": t("Pausado"), "Carregando áudio…": t("Carregando áudio…"),
        "Não foi possível reproduzir este arquivo neste navegador.": t("Não foi possível reproduzir este arquivo neste navegador."),
        "Toque em um controle do player para ativar o equalizador.": t("Toque em um controle do player para ativar o equalizador."),
        "Visualizador de áudio": t("Visualizador de áudio"),
        "Forma de onda da faixa: clique para mudar a posição": t("Forma de onda da faixa: clique para mudar a posição"),
        "Marcar posição": t("Marcar posição"), "Marcar A": t("Marcar A"), "Marcar B": t("Marcar B"),
        "Limpar loop": t("Limpar loop"), "Velocidade": t("Velocidade"), "Timer para dormir": t("Timer para dormir"),
        "Fim da faixa": t("Fim da faixa"), "Atalhos (?)": t("Atalhos (?)"),
        "Loop: A em {a}": t("Loop: A em {a}"), "Loop: {a} → {b}": t("Loop: {a} → {b}"),
        "Marque B depois de A (pelo menos 0,5 s).": t("Marque B depois de A (pelo menos 0,5 s)."),
        "Posição marcada em {time}.": t("Posição marcada em {time}."), "Pausa em {time}.": t("Pausa em {time}."),
        "Pausa no fim da faixa.": t("Pausa no fim da faixa."),
        "Timer para dormir: reprodução pausada.": t("Timer para dormir: reprodução pausada."),
        "Espaço": t("Espaço"), "Tocar ou pausar": t("Tocar ou pausar"),
        "← / →": "← / →", "Voltar ou avançar 5 s": t("Voltar ou avançar 5 s"),
        "Shift + ← / →": "Shift + ← / →", "Voltar ou avançar 30 s": t("Voltar ou avançar 30 s"),
        "↑ / ↓": "↑ / ↓", "Volume": t("Volume"), "N / P": "N / P", "Próxima ou anterior": t("Próxima ou anterior"),
        "M": "M", "Mudo": t("Mudo"), "B": "B", "A / S": "A / S", "Marcar A ou B do loop": t("Marcar A ou B do loop"),
        "L": "L", "[ / ]": "[ / ]", "Diminuir ou aumentar a velocidade": t("Diminuir ou aumentar a velocidade"),
        "?": "?", "Mostrar atalhos": t("Mostrar atalhos"),
        "Sincronizar letra": t("Sincronizar letra"), "Marcar linha (Enter)": t("Marcar linha (Enter)"),
        "Voltar linha": t("Voltar linha"), "Concluir": t("Concluir"), "Cancelar": t("Cancelar"),
        "Todas as linhas marcadas. Clique em Concluir.": t("Todas as linhas marcadas. Clique em Concluir."),
        "{done} de {total} linhas": t("{done} de {total} linhas"),
        "🎤 Karaokê": t("🎤 Karaokê"), "Modo karaokê": t("Modo karaokê"), "Sair (Esc)": t("Sair (Esc)"),
        "Sem letra para esta faixa.": t("Sem letra para esta faixa."),
    }
