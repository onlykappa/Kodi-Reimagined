"""The words only Android says, in the app's other five languages: Check for updates, Play on TV, and the sentences scripts/android_payload.py rewords
("this iPhone" -> "this phone", no AirPlay). A rewording changes the English a translation is found by, so without these Android would show English.
The iPhone's own words are not repeated here: they stand in scripts/phone_strings.json, and reword() gives them Android's name for the phone."""
import json
import re
from pathlib import Path

CODES = ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt')
FOLDER = 'migration/windows/service.kodi.windows.bootstrap/resources/language'
FIRST = 40000      # above the app's own numbers

# (English, Spanish, French, German, Italian, Portuguese)
WORDS = (
    # Check for updates (board v1.5/mobile-09, A to D)
    ('Keep Kodi open.', 'Deja Kodi abierto.', 'Laissez Kodi ouvert.', 'Kodi geöffnet lassen.', 'Tieni Kodi aperto.', 'Mantém o Kodi aberto.'),
    ('Allow Kodi to use your files, then try again.', 'Permite que Kodi use tus archivos y vuelve a intentarlo.', 'Autorisez Kodi à utiliser vos fichiers, puis réessayez.',
     'Kodi den Zugriff auf deine Dateien erlauben, dann erneut versuchen.', 'Consenti a Kodi di usare i tuoi file, poi riprova.', 'Permite que o Kodi use os teus ficheiros e tenta de novo.'),
    ('Let Kodi update itself', 'Permite que Kodi se actualice', 'Laisser Kodi se mettre à jour', 'Kodi sich selbst aktualisieren lassen', 'Lascia che Kodi si aggiorni', 'Deixa o Kodi atualizar-se'),
    ('Turn on the switch Android shows you, then come back.', 'Activa el interruptor que muestra Android y vuelve.',
     'Activez le bouton affiché par Android, puis revenez.', 'Den Schalter einschalten, den Android zeigt, dann zurückkommen.',
     'Attiva l’interruttore mostrato da Android, poi torna.', 'Liga o interruptor que o Android mostra e volta.'),
    ('Kodi closes for a moment. Open it again when it is done.', 'Kodi se cierra un momento. Ábrelo de nuevo cuando termine.', 'Kodi se ferme un instant. Rouvrez-le ensuite.',
     'Kodi schließt sich kurz. Danach wieder öffnen.', 'Kodi si chiude un momento. Riaprilo quando ha finito.', 'O Kodi fecha por um momento. Abre-o de novo no fim.'),
    ('Updating to %s', 'Actualizando a %s', 'Mise à jour vers %s', 'Aktualisierung auf %s', 'Aggiornamento a %s', 'A atualizar para %s'),
    ('Update was not installed', 'La actualización no se instaló', 'La mise à jour n’a pas été installée', 'Update wurde nicht installiert', 'L’aggiornamento non è stato installato', 'A atualização não foi instalada'),
    ('Tap Install', 'Toca Instalar', 'Touchez Installer', 'Auf Installieren tippen', 'Tocca Installa', 'Toca em Instalar'),
    ('Saved in My Files › Downloads › Kodi Updates', 'Guardado en Mis archivos › Descargas › Kodi Updates', 'Enregistré dans Mes fichiers › Téléchargements › Kodi Updates',
     'Gespeichert unter Eigene Dateien › Downloads › Kodi Updates', 'Salvato in Archivio › Download › Kodi Updates', 'Guardado em Os meus ficheiros › Transferências › Kodi Updates'),
    ('Say yes if Android asks', 'Di que sí si Android pregunta', 'Acceptez si Android le demande', 'Ja sagen, falls Android fragt', 'Di’ sì se Android lo chiede', 'Diz que sim se o Android perguntar'),
    ('It may ask you to allow installs from Kodi', 'Puede pedirte permitir instalaciones desde Kodi', 'Il peut demander d’autoriser les installations depuis Kodi',
     'Vielleicht sollst du Installationen aus Kodi erlauben', 'Può chiederti di consentire installazioni da Kodi', 'Pode pedir para permitires instalações do Kodi'),
    ('Tap Update', 'Toca Actualizar', 'Touchez Mettre à jour', 'Auf Aktualisieren tippen', 'Tocca Aggiorna', 'Toca em Atualizar'),
    ('On Android’s own screen', 'En la pantalla de Android', 'Sur l’écran d’Android', 'Auf dem Bildschirm von Android', 'Nella schermata di Android', 'No ecrã do próprio Android'),
    ('Open Android settings', 'Abrir ajustes de Android', 'Ouvrir les réglages Android', 'Android-Einstellungen öffnen', 'Apri impostazioni Android', 'Abrir definições do Android'),
    # Play on TV
    ('Waiting for the TV to start the video…', 'Esperando a que la TV inicie el vídeo…', 'En attente du démarrage de la vidéo sur la TV…', 'Warten, bis der TV das Video startet…',
     'In attesa che la TV avvii il video…', 'À espera de que a TV inicie o vídeo…'),
    ('The TV took the video but did not start it. You can go on watching on this phone, or try another version.',
     'La TV recibió el vídeo, pero no lo inició. Puedes seguir viéndolo en este teléfono o probar otra versión.',
     'La TV a reçu la vidéo mais ne l’a pas lancée. Vous pouvez continuer sur ce téléphone ou essayer une autre version.',
     'Der TV hat das Video bekommen, aber nicht gestartet. Auf diesem Telefon weiterschauen oder eine andere Version versuchen.',
     'La TV ha ricevuto il video ma non lo ha avviato. Puoi continuare su questo telefono o provare un’altra versione.',
     'A TV recebeu o vídeo, mas não o iniciou. Podes continuar a ver neste telemóvel ou experimentar outra versão.'),
    ('This TV does not say whether the video started. Is it playing on the TV?', 'Esta TV no indica si el vídeo ha empezado. ¿Se está reproduciendo en la TV?',
     'Cette TV n’indique pas si la vidéo a démarré. Est-elle en lecture sur la TV ?', 'Dieser TV sagt nicht, ob das Video läuft. Läuft es auf dem TV?',
     'Questa TV non dice se il video è partito. È in riproduzione sulla TV?', 'Esta TV não diz se o vídeo começou. Está a reproduzir na TV?'),
    ('This video reaches Kodi through the phone, and a TV cannot open that yet. Videos from a debrid service and Live channels work.',
     'Este vídeo llega a Kodi a través del teléfono y una TV aún no puede abrirlo. Los vídeos de un servicio debrid y los canales en directo funcionan.',
     'Cette vidéo arrive à Kodi par le téléphone, et une TV ne peut pas encore l’ouvrir. Les vidéos d’un service debrid et les chaînes en direct fonctionnent.',
     'Dieses Video kommt über das Telefon zu Kodi, das kann ein TV noch nicht öffnen. Videos von einem Debrid-Dienst und Live-Sender gehen.',
     'Questo video arriva a Kodi tramite il telefono e una TV non può ancora aprirlo. I video di un servizio debrid e i canali in diretta funzionano.',
     'Este vídeo chega ao Kodi pelo telemóvel e uma TV ainda não o consegue abrir. Vídeos de um serviço debrid e canais em direto funcionam.'),
    ('This source gives the video to this phone only, so a TV cannot open it. Try another version or another channel.',
     'Esta fuente solo entrega el vídeo a este teléfono, así que una TV no puede abrirlo. Prueba otra versión u otro canal.',
     'Cette source ne donne la vidéo qu’à ce téléphone : une TV ne peut pas l’ouvrir. Essayez une autre version ou une autre chaîne.',
     'Diese Quelle gibt das Video nur an dieses Telefon, ein TV kann es nicht öffnen. Andere Version oder anderen Sender versuchen.',
     'Questa fonte dà il video solo a questo telefono, quindi una TV non può aprirlo. Prova un’altra versione o un altro canale.',
     'Esta fonte só entrega o vídeo a este telemóvel, por isso uma TV não o abre. Experimenta outra versão ou outro canal.'),
    ('The video did not answer. Check your connection and try again.', 'El vídeo no respondió. Revisa la conexión y vuelve a intentarlo.',
     'La vidéo n’a pas répondu. Vérifiez la connexion et réessayez.', 'Das Video hat nicht geantwortet. Verbindung prüfen und erneut versuchen.',
     'Il video non ha risposto. Controlla la connessione e riprova.', 'O vídeo não respondeu. Verifica a ligação e tenta de novo.'),
    ('Looking for TVs on this Wi-Fi…', 'Buscando TV en esta Wi-Fi…', 'Recherche de TV sur ce Wi-Fi…', 'Suche TVs in diesem WLAN…', 'Cerco TV su questo Wi-Fi…', 'À procura de TVs neste Wi-Fi…'),
    ('The TV plays the video itself.', 'La TV reproduce el vídeo por sí sola.', 'La TV lit la vidéo elle-même.', 'Der TV spielt das Video selbst ab.', 'La TV riproduce il video da sola.', 'A TV reproduz o vídeo sozinha.'),
    ('No TV found. Check that it is on and on the same Wi-Fi.', 'No se encontró ninguna TV. Comprueba que esté encendida y en la misma Wi-Fi.',
     'Aucune TV trouvée. Vérifiez qu’elle est allumée et sur le même Wi-Fi.', 'Kein TV gefunden. Ist er an und im selben WLAN?',
     'Nessuna TV trovata. Controlla che sia accesa e sullo stesso Wi-Fi.', 'Nenhuma TV encontrada. Verifica se está ligada e no mesmo Wi-Fi.'),
    ('From this phone: keep Kodi open and on Wi-Fi.', 'Desde este teléfono: deja Kodi abierto y con Wi-Fi.', 'Depuis ce téléphone : laissez Kodi ouvert et en Wi-Fi.',
     'Von diesem Telefon: Kodi offen und im WLAN lassen.', 'Da questo telefono: tieni Kodi aperto e sul Wi-Fi.', 'A partir deste telemóvel: mantém o Kodi aberto e em Wi-Fi.'),
    ('Your TV couldn\'t reach this phone', 'La TV no pudo llegar a este teléfono', 'La TV n’a pas pu joindre ce téléphone', 'Der TV konnte dieses Telefon nicht erreichen',
     'La TV non ha raggiunto questo telefono', 'A TV não conseguiu chegar a este telemóvel'),
    ('Your TV couldn\'t reach this phone. Check that the TV and the phone are on the same Wi-Fi.', 'La TV no pudo llegar a este teléfono. Comprueba que ambos estén en la misma Wi-Fi.',
     'La TV n’a pas pu joindre ce téléphone. Vérifiez que les deux sont sur le même Wi-Fi.', 'Der TV konnte dieses Telefon nicht erreichen. Sind beide im selben WLAN?',
     'La TV non ha raggiunto questo telefono. Controlla che siano sullo stesso Wi-Fi.', 'A TV não chegou a este telemóvel. Verifica se ambos estão no mesmo Wi-Fi.'),
    ('This Roku has no player Play on TV can use (404). Add the free "Media Assistant" channel from the Roku Channel Store, then try again.',
     'Este Roku no tiene un reproductor que Play on TV pueda usar (404). Añade el canal gratuito "Media Assistant" desde la tienda de Roku y vuelve a intentarlo.',
     'Ce Roku n’a pas de lecteur utilisable par Play on TV (404). Ajoutez la chaîne gratuite "Media Assistant" depuis la boutique Roku, puis réessayez.',
     'Dieser Roku hat keinen Player für Play on TV (404). Den kostenlosen Kanal "Media Assistant" im Roku-Store hinzufügen, dann erneut versuchen.',
     'Questo Roku non ha un lettore usabile da Play on TV (404). Aggiungi il canale gratuito "Media Assistant" dallo store Roku, poi riprova.',
     'Este Roku não tem um leitor que o Play on TV possa usar (404). Adiciona o canal gratuito "Media Assistant" na loja Roku e tenta de novo.'),
    ('The TV may not show the subtitle you chose.', 'Puede que la TV no muestre el subtítulo elegido.', 'La TV n’affichera peut-être pas le sous-titre choisi.',
     'Der TV zeigt den gewählten Untertitel vielleicht nicht.', 'La TV potrebbe non mostrare il sottotitolo scelto.', 'A TV pode não mostrar a legenda escolhida.'),
    ('Roku, Chromecast, smart TV', 'Roku, Chromecast, smart TV', 'Roku, Chromecast, TV connectée', 'Roku, Chromecast, Smart-TV', 'Roku, Chromecast, smart TV', 'Roku, Chromecast, smart TV'),
    ('Play on TV is in the video controls.', 'Play on TV está en los controles del vídeo.', 'Play on TV se trouve dans les commandes vidéo.',
     'Play on TV liegt in der Videosteuerung.', 'Play on TV è nei comandi del video.', 'O Play on TV está nos controlos do vídeo.'),
    ('Start a video', 'Inicia un vídeo', 'Lancez une vidéo', 'Ein Video starten', 'Avvia un video', 'Inicia um vídeo'),
    ('Then tap the TV button in the video controls.', 'Luego toca el botón de TV en los controles.', 'Puis touchez le bouton TV dans les commandes.',
     'Dann die TV-Taste in der Steuerung antippen.', 'Poi tocca il pulsante TV nei comandi.', 'Depois toca no botão TV nos controlos.'),
    ('Pick your TV', 'Elige tu TV', 'Choisissez votre TV', 'TV wählen', 'Scegli la TV', 'Escolhe a tua TV'),
    ('Roku, Chromecast, Google TV or a smart TV on the same Wi-Fi.', 'Roku, Chromecast, Google TV o una smart TV en la misma Wi-Fi.',
     'Roku, Chromecast, Google TV ou une TV connectée sur le même Wi-Fi.', 'Roku, Chromecast, Google TV oder Smart-TV im selben WLAN.',
     'Roku, Chromecast, Google TV o una smart TV sullo stesso Wi-Fi.', 'Roku, Chromecast, Google TV ou uma smart TV no mesmo Wi-Fi.'),
    ('The TV plays it itself', 'La TV lo reproduce sola', 'La TV le lit elle-même', 'Der TV spielt es selbst', 'La TV lo riproduce da sola', 'A TV reprodu-lo sozinha'),
    ('On a Roku, add the free Media Assistant channel first.', 'En un Roku, añade antes el canal gratuito Media Assistant.', 'Sur un Roku, ajoutez d’abord la chaîne gratuite Media Assistant.',
     'Auf einem Roku zuerst den kostenlosen Kanal Media Assistant hinzufügen.', 'Su un Roku aggiungi prima il canale gratuito Media Assistant.', 'Num Roku, adiciona primeiro o canal gratuito Media Assistant.'),
    ('If it cannot', 'Si no puede', 'Si elle ne peut pas', 'Wenn er nicht kann', 'Se non ci riesce', 'Se não conseguir'),
    ('Videos from Google Drive or saved on the phone do not reach a TV yet.', 'Los vídeos de Google Drive o guardados en el teléfono aún no llegan a una TV.',
     'Les vidéos de Google Drive ou du téléphone n’arrivent pas encore sur une TV.', 'Videos von Google Drive oder vom Telefon erreichen noch keinen TV.',
     'I video da Google Drive o salvati sul telefono non arrivano ancora alla TV.', 'Vídeos do Google Drive ou guardados no telemóvel ainda não chegam à TV.'),
    ('It is in your Download folder, under %s.', 'Está en tu carpeta Descargas, en %s.', 'Il est dans votre dossier Téléchargements, sous %s.', 'Es liegt im Download-Ordner unter %s.',
     'Si trova nella cartella Download, in %s.', 'Está na pasta Transferências, em %s.'),
    ('It is in %s.', 'Está en %s.', 'Il est dans %s.', 'Es liegt in %s.', 'Si trova in %s.', 'Está em %s.'),
    ('Share this .log when reporting a problem.', 'Comparte este .log al informar de un problema.', 'Joignez ce .log pour signaler un problème.',
     'Diese .log-Datei beim Melden eines Problems mitschicken.', 'Condividi questo .log quando segnali un problema.', 'Partilha este .log ao comunicar um problema.'),
    # Files and add-ons
    ('Download folder', 'Carpeta Descargas', 'Dossier Téléchargements', 'Download-Ordner', 'Cartella Download', 'Pasta Transferências'),
    ('A .txt file on this phone', 'Un archivo .txt de este teléfono', 'Un fichier .txt sur ce téléphone', 'Eine .txt-Datei auf diesem Telefon', 'Un file .txt su questo telefono', 'Um ficheiro .txt neste telemóvel'),
    ('Download it', 'Descargarla', 'La télécharger', 'Herunterladen', 'Scaricala', 'Transferir'),
    # Notifications and background
    ('Off in phone settings', 'Desactivado en los ajustes del teléfono', 'Désactivé dans les réglages du téléphone', 'In den Telefoneinstellungen aus', 'Disattivato nelle impostazioni del telefono', 'Desligado nas definições do telemóvel'),
    ('refused in phone settings', 'rechazado en los ajustes del teléfono', 'refusé dans les réglages du téléphone', 'in den Telefoneinstellungen abgelehnt', 'rifiutato nelle impostazioni del telefono', 'recusado nas definições do telemóvel'),
    ('Kodi cannot send phone notifications on Android yet. Messages inside Kodi still work.', 'Kodi aún no puede enviar notificaciones en Android. Los mensajes dentro de Kodi funcionan.',
     'Kodi ne peut pas encore envoyer de notifications sur Android. Les messages dans Kodi fonctionnent.', 'Kodi kann auf Android noch keine Mitteilungen senden. Meldungen in Kodi gehen.',
     'Kodi non può ancora inviare notifiche su Android. I messaggi dentro Kodi funzionano.', 'O Kodi ainda não envia notificações no Android. As mensagens dentro do Kodi funcionam.'),
    ('Phone notifications are off for Kodi. Turn them on in the phone settings, then try again.', 'Las notificaciones de Kodi están desactivadas. Actívalas en los ajustes del teléfono y vuelve a intentarlo.',
     'Les notifications de Kodi sont désactivées. Activez-les dans les réglages du téléphone, puis réessayez.', 'Mitteilungen für Kodi sind aus. In den Telefoneinstellungen einschalten und erneut versuchen.',
     'Le notifiche di Kodi sono disattivate. Attivale nelle impostazioni del telefono e riprova.', 'As notificações do Kodi estão desligadas. Liga-as nas definições do telemóvel e tenta de novo.'),
    ('Test notification: phone alerts work.', 'Notificación de prueba: los avisos del teléfono funcionan.', 'Notification test : les alertes du téléphone fonctionnent.',
     'Testmitteilung: Telefonhinweise gehen.', 'Notifica di prova: gli avvisi del telefono funzionano.', 'Notificação de teste: os alertas do telemóvel funcionam.'),
    ('A call or another app took the audio from Kodi, so downloads and uploads wait. They carry on when you open Kodi.',
     'Una llamada u otra app tomó el audio de Kodi, así que las descargas y subidas esperan. Siguen al abrir Kodi.',
     'Un appel ou une autre appli a pris le son de Kodi : téléchargements et envois attendent. Ils reprennent quand vous ouvrez Kodi.',
     'Ein Anruf oder eine andere App hat Kodi den Ton genommen, Downloads und Uploads warten. Sie laufen weiter, wenn du Kodi öffnest.',
     'Una chiamata o un’altra app ha preso l’audio a Kodi: download e caricamenti aspettano. Riprendono quando apri Kodi.',
     'Uma chamada ou outra app tirou o áudio ao Kodi, por isso transferências e envios esperam. Continuam quando abrires o Kodi.'),
    ("%s had been updated from a repository without the app's fixes; the app's own copies are back. Restart Kodi to finish.",
     '%s se había actualizado desde un repositorio sin las correcciones de la app; vuelven las copias de la app. Reinicia Kodi para terminar.',
     '%s avait été mis à jour depuis un dépôt sans les correctifs de l’appli ; les copies de l’appli sont revenues. Redémarrez Kodi pour terminer.',
     '%s war aus einer Quelle ohne die Korrekturen der App aktualisiert worden; die Fassung der App ist zurück. Kodi neu starten.',
     '%s era stato aggiornato da un repository senza le correzioni dell’app; sono tornate le copie dell’app. Riavvia Kodi per finire.',
     '%s tinha sido atualizado de um repositório sem as correções da app; voltaram as cópias da app. Reinicia o Kodi para terminar.'),
    # Library, preparing and Premiumize
    ('%d episode is made ready for Kodi again, from the file on Google Drive.', '%d episodio se vuelve a preparar para Kodi, a partir del archivo en Google Drive.',
     '%d épisode est à nouveau préparé pour Kodi, à partir du fichier sur Google Drive.', '%d Folge wird erneut für Kodi vorbereitet, aus der Datei auf Google Drive.',
     '%d episodio viene preparato di nuovo per Kodi, dal file su Google Drive.', '%d episódio é novamente preparado para o Kodi, a partir do ficheiro no Google Drive.'),
    ('%d episodes are made ready for Kodi again, one after another, from the files on Google Drive.', '%d episodios se vuelven a preparar para Kodi, uno tras otro, a partir de los archivos en Google Drive.',
     '%d épisodes sont à nouveau préparés pour Kodi, l’un après l’autre, à partir des fichiers sur Google Drive.', '%d Folgen werden nacheinander erneut für Kodi vorbereitet, aus den Dateien auf Google Drive.',
     '%d episodi vengono preparati di nuovo per Kodi, uno dopo l’altro, dai file su Google Drive.', '%d episódios são novamente preparados para o Kodi, um após o outro, a partir dos ficheiros no Google Drive.'),
    ('%d ready for Kodi.', '%d listos para Kodi.', '%d prêts pour Kodi.', '%d bereit für Kodi.', '%d pronti per Kodi.', '%d prontos para o Kodi.'),
    ("%d videos can't be made ready for Kodi yet: %s.\nThey still play in Kodi as they are.\nFind Another Version (the show's ••• › Pick Better Versions) gets one that needs nothing.",
     '%d vídeos aún no se pueden preparar para Kodi: %s.\nEn Kodi se ven tal cual.\nBuscar otra versión (••• de la serie › Elegir mejores versiones) trae una que no necesita nada.',
     '%d vidéos ne peuvent pas encore être préparées pour Kodi : %s.\nElles se lisent dans Kodi.\nTrouver une autre version (••• de la série › Choisir de meilleures versions) en prend une sans préparation.',
     '%d Videos lassen sich noch nicht für Kodi vorbereiten: %s.\nIn Kodi laufen sie wie bisher.\nAndere Version suchen (••• der Serie › Bessere Versionen wählen) holt eine, die nichts braucht.',
     '%d video non si possono ancora preparare per Kodi: %s.\nIn Kodi si vedono come sono.\nTrova un’altra versione (••• della serie › Scegli versioni migliori) ne prende una senza preparazione.',
     '%d vídeos ainda não podem ser preparados para o Kodi: %s.\nNo Kodi dão como estão.\nProcurar outra versão (••• da série › Escolher versões melhores) traz uma que não precisa de nada.'),
    ("This video can't be made ready for Kodi yet: %s.\nIt still plays in Kodi as it is.", 'Este vídeo aún no puede prepararse para Kodi: %s.\nEn Kodi se sigue viendo tal cual.',
     'Cette vidéo ne peut pas encore être préparée pour Kodi : %s.\nElle se lit toujours dans Kodi.', 'Dieses Video lässt sich noch nicht für Kodi vorbereiten: %s.\nIn Kodi läuft es wie bisher.',
     'Questo video non si può ancora preparare per Kodi: %s.\nIn Kodi si vede come prima.', 'Este vídeo ainda não pode ser preparado para o Kodi: %s.\nNo Kodi continua a dar como está.'),
    ("This video can't be made ready for Kodi yet: %s.\nIt still plays in Kodi as it is.\nFind Another Version (the show's ••• › Pick Better Versions) gets one that needs nothing.",
     'Este vídeo aún no se puede preparar para Kodi: %s.\nEn Kodi se ve tal cual.\nBuscar otra versión (••• de la serie › Elegir mejores versiones) trae una que no necesita nada.',
     'Cette vidéo ne peut pas encore être préparée pour Kodi : %s.\nElle se lit dans Kodi.\nTrouver une autre version (••• de la série › Choisir de meilleures versions) en prend une sans préparation.',
     'Dieses Video lässt sich noch nicht für Kodi vorbereiten: %s.\nIn Kodi läuft es wie bisher.\nAndere Version suchen (••• der Serie › Bessere Versionen wählen) holt eine, die nichts braucht.',
     'Questo video non si può ancora preparare per Kodi: %s.\nIn Kodi si vede com’è.\nTrova un’altra versione (••• della serie › Scegli versioni migliori) ne prende una senza preparazione.',
     'Este vídeo ainda não pode ser preparado para o Kodi: %s.\nNo Kodi dá como está.\nProcurar outra versão (••• da série › Escolher versões melhores) traz uma que não precisa de nada.'),
    ('Converted for your TV if it needs it', 'Convertido para tu TV si hace falta', 'Converti pour votre TV si besoin', 'Bei Bedarf für deinen TV gewandelt', 'Convertito per la TV se serve', 'Convertido para a TV se preciso'),
    ('Converting for your TV', 'Convirtiendo para tu TV', 'Conversion pour votre TV', 'Wird für deinen TV gewandelt', 'Conversione per la TV', 'A converter para a TV'),
    ('Ready on this phone and your TV', 'Listo en este teléfono y tu TV', 'Prêt sur ce téléphone et votre TV', 'Bereit auf diesem Telefon und deinem TV', 'Pronto su questo telefono e sulla TV', 'Pronto neste telemóvel e na TV'),
    ('Play on this phone while Kodi gets it ready.', 'Mira en este teléfono mientras Kodi lo prepara.', 'Regardez sur ce téléphone pendant que Kodi la prépare.',
     'Auf diesem Telefon ansehen, während Kodi es vorbereitet.', 'Guarda su questo telefono mentre Kodi lo prepara.', 'Vê neste telemóvel enquanto o Kodi prepara.'),
    ('Seeks straight away', 'Salta al instante', 'Avance immédiate', 'Spult sofort', 'Avanza subito', 'Avança no instante'),
    ('Getting it ready for Kodi', 'Preparándolo para Kodi', 'Préparation pour Kodi', 'Wird für Kodi vorbereitet', 'Preparo per Kodi', 'A preparar para o Kodi'),
    ('Not made ready for Kodi', 'No preparado para Kodi', 'Pas préparé pour Kodi', 'Nicht für Kodi vorbereitet', 'Non preparato per Kodi', 'Não preparado para o Kodi'),
    ('Not ready for Kodi', 'No listo para Kodi', 'Pas prêt pour Kodi', 'Nicht bereit für Kodi', 'Non pronto per Kodi', 'Não pronto para o Kodi'),
    ('Made ready for Kodi in the background', 'Preparado para Kodi en segundo plano', 'Préparé pour Kodi en arrière-plan', 'Im Hintergrund für Kodi vorbereitet', 'Preparato per Kodi in background',
     'Preparado para o Kodi em segundo plano'),
    ('Prepared for Kodi', 'Preparado para Kodi', 'Préparé pour Kodi', 'Für Kodi vorbereitet', 'Preparato per Kodi', 'Preparado para o Kodi'),
    ('Preparing for Kodi', 'Preparando para Kodi', 'Préparation pour Kodi', 'Vorbereitung für Kodi', 'Preparazione per Kodi', 'A preparar para o Kodi'),
    ('One file that plays in Kodi, with no drop in picture quality.', 'Un archivo que va en Kodi, sin perder calidad de imagen.', 'Un seul fichier pour Kodi, sans perte d’image.',
     'Eine Datei für Kodi, ohne Qualitätsverlust beim Bild.', 'Un file per Kodi, senza perdita di qualità video.', 'Um ficheiro para o Kodi, sem perda de imagem.'),
    ('Nothing is kept afterwards, so there is nothing for AI Upscale to use.', 'No se guarda nada, así que AI Upscale no tiene qué usar.', 'Rien n’est conservé : AI Upscale n’a rien à utiliser.',
     'Nichts bleibt gespeichert, also hat AI Upscale nichts zu nutzen.', 'Non resta nulla, quindi AI Upscale non ha nulla da usare.', 'Nada fica guardado, logo o AI Upscale não tem o que usar.'),
    ('AI Upscale can use it.', 'AI Upscale puede usarlo.', 'AI Upscale peut l’utiliser.', 'AI Upscale kann es nutzen.', 'AI Upscale può usarlo.', 'O AI Upscale pode usá-lo.'),
    ('Preparing videos for Kodi is turned off. Turn it on and check now?', 'La preparación de vídeos para Kodi está desactivada. ¿Activarla y comprobar ahora?',
     'La préparation pour Kodi est désactivée. L’activer et vérifier ?', 'Die Vorbereitung für Kodi ist aus. Einschalten und jetzt prüfen?',
     'La preparazione per Kodi è disattivata. Attivarla e controllare ora?', 'A preparação para o Kodi está desligada. Ligar e verificar agora?'),
    ('Preparing videos for Kodi is turned off. Turn it on so this can happen?', 'La preparación de vídeos para Kodi está desactivada. ¿Activarla para hacerlo?',
     'La préparation pour Kodi est désactivée. L’activer pour cela ?', 'Die Vorbereitung für Kodi ist aus. Dafür einschalten?',
     'La preparazione per Kodi è disattivata. Attivarla per farlo?', 'A preparação para o Kodi está desligada. Ligar para isto?'),
    ('Getting this video ready for Kodi stopped: %s.', 'Se paró la preparación de este vídeo para Kodi: %s.', 'La préparation pour Kodi s’est arrêtée : %s.',
     'Die Vorbereitung für Kodi stoppte: %s.', 'La preparazione per Kodi si è fermata: %s.', 'A preparação para o Kodi parou: %s.'),
    ('Stop converting %s? It stays in your library as it is and plays on this phone. Library status can convert it later for Play on TV.',
     '¿Dejar de convertir %s? Se queda en tu biblioteca como está y se ve en este teléfono. Estado de la biblioteca puede convertirlo luego para la TV.',
     'Arrêter la conversion de %s ? Il reste dans la bibliothèque et se lit sur ce téléphone. Vous pourrez le convertir plus tard pour la TV.',
     'Konvertieren von %s beenden? Es bleibt in der Bibliothek und läuft auf diesem Telefon. Später für die TV konvertierbar.',
     'Interrompere la conversione di %s? Resta nella libreria e si vede su questo telefono. Potrai convertirlo dopo per la TV.',
     'Parar a conversão de %s? Fica na biblioteca e toca neste telemóvel. Podes convertê-lo depois para a TV.'),
    ('Tap the lines on the right to move a video. – keeps a video as it is (it still plays on this phone); Library status can prepare it later.',
     'Toca las líneas de la derecha para mover un vídeo. – lo deja como está (se sigue viendo); el estado de la biblioteca puede prepararlo luego.',
     'Touchez les lignes à droite pour déplacer une vidéo. – la garde telle quelle ; vous pourrez la préparer plus tard.', 'Rechts auf die Linien tippen, um zu verschieben. – lässt das Video so; später vorbereitbar.',
     'Tocca le righe a destra per spostare un video. – lo lascia com’è; potrai prepararlo dopo.', 'Toca nas linhas à direita para mover um vídeo. – mantém como está; podes prepará-lo depois.'),
    ('These are on Google Drive and play in Kodi. Preparing only makes them fast to open and ready for Kodi.', 'Están en Google Drive y se ven en Kodi. Prepararlos solo acelera la apertura.',
     'Elles sont sur Drive et se lisent dans Kodi. La préparation sert juste à ouvrir vite.', 'Sie liegen auf Drive und laufen in Kodi. Vorbereiten macht nur das Öffnen schnell.',
     'Sono su Drive e si vedono in Kodi. Prepararli serve solo ad aprirli subito.', 'Estão no Drive e dão no Kodi. Preparar só acelera a abertura.'),
    ("They play in Kodi; they just aren't made ready for Kodi. Review them to try again, keep them as they are or find another version.",
     'Se ven en Kodi; solo no están preparados. Revísalos para reintentar, dejarlos o buscar otra versión.', 'Ils se lisent dans Kodi mais ne sont pas préparés. Revoyez-les : réessayer, garder ou changer.',
     'Sie laufen in Kodi, sind nur nicht vorbereitet. Prüfen: wiederholen, lassen oder andere Version.', 'Si vedono in Kodi; solo non sono preparati. Controllali: riprova, lascia o cambia versione.',
     'Dão no Kodi; só não estão preparados. Revê para repetir, manter ou trocar de versão.'),
    ("It has DVD picture subtitles or a second video track an MP4 can't keep, so it isn't made ready for Kodi. ", 'Tiene subtítulos de DVD o una segunda pista de vídeo que MP4 no admite, así que no se prepara para Kodi. ',
     'Sous-titres DVD ou 2ᵉ piste vidéo impossibles en MP4 : pas préparée pour Kodi. ', 'DVD-Untertitel oder zweite Videospur passen nicht in MP4, daher nicht für Kodi vorbereitet. ',
     'Ha sottotitoli DVD o una seconda traccia video non adatti a MP4: non è preparato per Kodi. ', 'Tem legendas de DVD ou 2.ª faixa de vídeo que o MP4 não aceita, por isso não é preparado para o Kodi. '),
    ("This file has DVD picture subtitles or a second video track an MP4 can't keep, so it couldn't be made ready for Kodi.",
     'Este archivo tiene subtítulos de imagen DVD o una segunda pista de vídeo que un MP4 no admite; no se pudo preparar para Kodi.',
     'Ce fichier a des sous-titres image DVD ou une 2e piste vidéo qu’un MP4 ne garde pas : pas prêt pour Kodi.', 'Die Datei hat DVD-Bilduntertitel oder eine zweite Videospur, die MP4 nicht kann; nicht für Kodi vorbereitet.',
     'Il file ha sottotitoli a immagine DVD o una seconda traccia video che l’MP4 non tiene: non pronto per Kodi.', 'O ficheiro tem legendas de imagem DVD ou uma 2.ª faixa de vídeo que o MP4 não guarda; não ficou pronto para o Kodi.'),
    (", so it isn't made ready for Kodi.", ', así que no se prepara para Kodi.', ' : pas préparée pour Kodi.', ', daher nicht für Kodi vorbereitet.', ', quindi non è preparato per Kodi.', ', por isso não é preparado para o Kodi.'),
    (" still plays in Kodi; it couldn't be made to start faster.", ' se sigue viendo en Kodi; no se pudo hacer que empiece antes.', ' se lit toujours dans Kodi ; son démarrage n’a pas pu être accéléré.',
     ' läuft weiter in Kodi; der Start ließ sich nicht beschleunigen.', ' si vede ancora in Kodi; non è stato possibile velocizzarne l’avvio.', ' continua a dar no Kodi; não foi possível acelerar o arranque.'),
    (" still plays in Kodi; it couldn't be made to start faster. ", ' se sigue viendo en Kodi; no se pudo hacer que empiece antes. ', ' se lit toujours dans Kodi ; son démarrage n’a pas pu être accéléré. ',
     ' läuft weiter in Kodi; der Start ließ sich nicht beschleunigen. ', ' si vede ancora in Kodi; non è stato possibile velocizzarne l’avvio. ', ' continua a dar no Kodi; não foi possível acelerar o arranque. '),
    ('All your folders and videos', 'Todas tus carpetas y vídeos', 'Tous vos dossiers et vidéos', 'Alle deine Ordner und Videos', 'Tutte le tue cartelle e i video', 'Todas as tuas pastas e vídeos'),
    ('Your files stay in your account', 'Tus archivos siguen en tu cuenta', 'Vos fichiers restent sur le compte', 'Deine Dateien bleiben im Konto', 'I file restano nel tuo account', 'Os ficheiros ficam na conta'),
    ('In Movies and TV shows', 'En Películas y Series', 'Dans Films et Séries', 'Bei Filmen und Serien', 'In Film e Serie TV', 'Em Filmes e Séries'),
    ('Hidden from Movies and TV shows', 'Oculto de Películas y Series', 'Masqué de Films et Séries', 'Bei Filmen und Serien ausgeblendet', 'Nascosto da Film e Serie TV', 'Oculto de Filmes e Séries'),
    # Browser sign-ins
    ('Opens AllDebrid in your browser. Come back to Kodi afterwards.', 'Abre AllDebrid en el navegador. Vuelve a Kodi después.', 'Ouvre AllDebrid dans le navigateur. Revenez ensuite à Kodi.',
     'Öffnet AllDebrid im Browser. Danach zu Kodi zurück.', 'Apre AllDebrid nel browser. Poi torna a Kodi.', 'Abre o AllDebrid no navegador. Volta depois ao Kodi.'),
    ('Opens TorBox in your browser. Come back to Kodi afterwards.', 'Abre TorBox en el navegador. Vuelve a Kodi después.', 'Ouvre TorBox dans le navigateur. Revenez ensuite à Kodi.',
     'Öffnet TorBox im Browser. Danach zu Kodi zurück.', 'Apre TorBox nel browser. Poi torna a Kodi.', 'Abre o TorBox no navegador. Volta depois ao Kodi.'),
    ('Opens its plans page in your browser. Kodi checks again when you come back.', 'Abre sus planes en el navegador. Kodi vuelve a comprobar al volver.',
     'Ouvre ses offres dans le navigateur. Kodi revérifie à votre retour.', 'Öffnet die Tarife im Browser. Kodi prüft bei Rückkehr erneut.', 'Apre i piani nel browser. Al ritorno Kodi ricontrolla.',
     'Abre os planos no navegador. O Kodi verifica quando voltares.'),
    ('Opens its upgrade page in your browser. Kodi checks again when you come back.', 'Abre la página para mejorar en el navegador. Kodi comprueba al volver.',
     'Ouvre la page d’abonnement dans le navigateur. Kodi revérifie ensuite.', 'Öffnet die Upgrade-Seite im Browser. Kodi prüft bei Rückkehr erneut.',
     'Apre la pagina di upgrade nel browser. Al ritorno Kodi ricontrolla.', 'Abre a página de upgrade no navegador. O Kodi verifica quando voltares.'),
    ('Finish signing in in your browser, then come back. This page closes by itself when you are signed in. If it takes too long, the buttons come back in a moment.',
     'Termina en el navegador y vuelve. Esta página se cierra sola; si tarda, los botones vuelven.', 'Terminez dans le navigateur puis revenez. La page se ferme seule ; sinon les boutons reviennent.',
     'Im Browser anmelden und zurückkommen. Die Seite schließt sich selbst; sonst kommen die Knöpfe wieder.', 'Completa nel browser e torna. La pagina si chiude da sola; se tarda, tornano i pulsanti.',
     'Termina no navegador e volta. A página fecha sozinha; se demorar, os botões voltam.'),
    # Settings, menus and this phone
    ('Display, sound, input and the rest of how Kodi runs on this phone.', 'Pantalla, sonido, entrada y el resto del funcionamiento en este teléfono.', 'Affichage, son, commandes et le reste sur ce téléphone.',
     'Anzeige, Ton, Eingabe und der Rest auf diesem Telefon.', 'Schermo, audio, input e il resto su questo telefono.', 'Ecrã, som, controlos e o resto neste telemóvel.'),
    ('How this phone appears to other devices, and the remotes that can control it.', 'Cómo se muestra este teléfono a otros y qué mandos lo controlan.', 'Comment ce téléphone apparaît et quelles télécommandes le pilotent.',
     'Wie dieses Telefon erscheint und welche Fernbedienungen es steuern.', 'Come appare questo telefono e quali telecomandi lo controllano.', 'Como este telemóvel aparece e que comandos o controlam.'),
    ('THIS PHONE', 'ESTE TELÉFONO', 'CE TÉLÉPHONE', 'DIESES TELEFON', 'QUESTO TELEFONO', 'ESTE TELEMÓVEL'),
    ('AI Upscale is not available on this phone.', 'El escalado con IA no está disponible en este teléfono.', 'L’upscaling IA n’est pas disponible sur ce téléphone.',
     'KI-Upscaling ist auf diesem Telefon nicht verfügbar.', 'L’upscaling IA non è disponibile su questo telefono.', 'O upscaling IA não está disponível neste telemóvel.'),
    ('Not available on this phone', 'No disponible en este teléfono', 'Indisponible sur ce téléphone', 'Auf diesem Telefon nicht verfügbar', 'Non disponibile su questo telefono', 'Não disponível neste telemóvel'),
    ('No subtitle files on this phone', 'No hay subtítulos en este teléfono', 'Aucun sous-titre sur ce téléphone', 'Keine Untertitel auf diesem Telefon', 'Nessun sottotitolo su questo telefono', 'Sem legendas neste telemóvel'),
    ('Phone navigation / recovery', 'Navegación / recuperación del teléfono', 'Navigation / secours téléphone', 'Telefon-Navigation / Rettung', 'Navigazione / ripristino telefono', 'Navegação / recuperação do telemóvel'),
    ('Navigation / Recovery', 'Navegación / Recuperación', 'Navigation / Secours', 'Navigation / Rettung', 'Navigazione / Ripristino', 'Navegação / Recuperação'),
    ('Phone and Google Drive', 'Teléfono y Google Drive', 'Téléphone et Google Drive', 'Telefon und Google Drive', 'Telefono e Google Drive', 'Telemóvel e Google Drive'),
    ('this phone', 'este teléfono', 'ce téléphone', 'dieses Telefon', 'questo telefono', 'este telemóvel'),
    ('Umbrella has not been ported to this phone build yet. It will appear here once it is.', 'Umbrella aún no está en esta versión para teléfono. Aparecerá aquí cuando lo esté.',
     'Umbrella n’est pas encore dans cette version téléphone. Il apparaîtra ici ensuite.', 'Umbrella ist in dieser Telefonversion noch nicht da. Es erscheint hier, sobald es so weit ist.',
     'Umbrella non è ancora in questa versione per telefono. Comparirà qui quando ci sarà.', 'O Umbrella ainda não está nesta versão para telemóvel. Aparece aqui quando estiver.'),
    ('Download — not available on Android yet', 'Descargar: aún no en Android', 'Télécharger : pas encore sur Android', 'Herunterladen – auf Android noch nicht', 'Scarica — non ancora su Android', 'Transferir — ainda não no Android'),
    ('Inspect add-on errors before proceeding. Select the Kodi Reimagined skin now? Kodi may ask you to confirm the skin change.',
     'Revisa los errores de complementos antes de seguir. ¿Elegir ahora la apariencia Kodi Reimagined? Kodi puede pedir que confirmes el cambio.',
     'Vérifiez les erreurs d’extensions avant de continuer. Choisir l’habillage Kodi Reimagined ? Kodi peut demander confirmation.',
     'Vorher Add-on-Fehler prüfen. Jetzt den Skin Kodi Reimagined wählen? Kodi fragt eventuell nach einer Bestätigung.',
     'Controlla gli errori degli add-on prima di continuare. Scegliere ora la skin Kodi Reimagined? Kodi può chiederti conferma.',
     'Verifica os erros dos add-ons antes de continuar. Escolher agora o skin Kodi Reimagined? O Kodi pode pedir confirmação.'),
    ('Android only', 'Solo Android', 'Android uniquement', 'Nur Android', 'Solo Android', 'Só Android'),
    ('This helper refuses to change a Steam Deck or other Kodi installation.', 'Este asistente no modifica una instalación de Kodi en Steam Deck u otra.',
     'Cet assistant refuse de modifier une installation Kodi sur Steam Deck ou autre.', 'Dieser Helfer ändert keine Kodi-Installation auf Steam Deck oder anderswo.',
     'Questo assistente non modifica un’installazione di Kodi su Steam Deck o altro.', 'Este assistente não altera uma instalação do Kodi na Steam Deck ou outra.'),
    ('%s \u00b7 Keep Kodi open. If it closes, it carries on next time', '%s \u00b7 Deja Kodi abierto. Si se cierra, sigue la próxima vez',
     '%s \u00b7 Laissez Kodi ouvert. S’il se ferme, la suite viendra la prochaine fois', '%s \u00b7 Kodi offen lassen. Schließt es, geht es beim nächsten Mal weiter',
     '%s \u00b7 Tieni Kodi aperto. Se si chiude, riprende la prossima volta', '%s \u00b7 Mantém o Kodi aberto. Se fechar, continua da próxima vez'),
    # The notices about downloads in Android's own notification area (board v1.5/mobile-15)
    ('Paused: not enough room', 'En pausa: no hay espacio', 'En pause : pas assez de place', 'Angehalten: zu wenig Platz', 'In pausa: spazio insufficiente', 'Em pausa: sem espaço suficiente'),
    ('%s is at %d%%. Free some space to go on.', '%s va por el %d%%. Libera espacio para continuar.', '%s en est à %d%%. Libérez de la place pour continuer.',
     '%s ist bei %d%%. Platz schaffen, dann geht es weiter.', '%s è al %d%%. Libera spazio per continuare.', '%s está em %d%%. Liberta espaço para continuar.'),
)

# Sentences of pages that are not joined yet (android_payload.COMING). Once they are, move them to WORDS: the test there finds words nobody uses.
LATER = (
    # Install from zip file (board v1.5/mobile-22)
    ('Look in another folder on this phone', 'Buscar en otra carpeta de este teléfono', 'Chercher dans un autre dossier de ce téléphone', 'In einem anderen Ordner auf diesem Telefon suchen',
     'Cerca in un’altra cartella di questo telefono', 'Procurar noutra pasta deste telemóvel'),
)


def _quote(text):
    return '"%s"' % text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


# The iPhone's own words (scripts/phone_strings.json) reach Android with its name for the device changed, in each language.
DEVICE = (
    (('este iPhone', 'este teléfono'), ('iPhone', 'teléfono')),
    (('cet iPhone', 'ce téléphone'), ('de l’iPhone', 'du téléphone'), ('l’iPhone', 'le téléphone'), ('sur iPhone', 'sur le téléphone'), ('iPhone', 'téléphone')),
    (('iPhone', 'Telefon'),),
    (('sull’iPhone', 'sul telefono'), ('dell’iPhone', 'del telefono'), ('su iPhone', 'sul telefono'), ('iPhone', 'telefono')),
    (('iPhone', 'telemóvel'),),
)
# Rows of that table whose sentence says something else on Android (no Share, AirDrop, Files app or AirPlay): the English comes from android_payload's swaps,
# the translations from here. Without them the other five languages went on describing the iPhone.
ANEW = (
    ('Files sent to Kodi', 'Archivos enviados a Kodi', 'Fichiers envoyés à Kodi', 'An Kodi gesendete Dateien', 'File inviati a Kodi', 'Ficheiros enviados para o Kodi'),
    ('Every movie and show in Google Drive › Kodi Downloads is prepared once, so seeking on Kodi never waits. Check now to see what is ready, waiting or paused.',
     'Cada película y serie en Google Drive › Kodi Downloads se prepara una vez, para saltar en Kodi sin esperas. Compruébalo ahora para ver qué está listo, en espera o en pausa.',
     'Chaque film et série dans Google Drive › Kodi Downloads est préparé une fois, pour avancer sans attendre dans Kodi. Vérifiez ce qui est prêt, en attente ou en pause.',
     'Jeder Film und jede Serie in Google Drive › Kodi Downloads wird einmal vorbereitet, damit Spulen in Kodi nie wartet. Jetzt prüfen, was bereit ist, wartet oder pausiert.',
     'Ogni film e serie in Google Drive › Kodi Downloads viene preparato una volta, così scorrere in Kodi non richiede attese. Controlla ora cosa è pronto, in attesa o in pausa.',
     'Cada filme e série no Google Drive › Kodi Downloads é preparado uma vez, para avançar no Kodi sem esperas. Verifica agora o que está pronto, em espera ou em pausa.'),
    ('Zips in your Download folder and in the Kodi folder are listed, newest first.', 'Aquí salen los zip de tu carpeta Descargas y de la carpeta de Kodi, primero los nuevos.',
     'Les zip de votre dossier Téléchargements et du dossier Kodi, les plus récents d’abord.', 'Zips aus dem Download-Ordner und dem Kodi-Ordner, neueste zuerst.',
     'Gli zip della cartella Download e della cartella Kodi, prima i più recenti.', 'Os zips da pasta Transferências e da pasta do Kodi, os mais recentes primeiro.'),
    ('No zip files yet. Save one in your Download folder, then open this page again.', 'Aún no hay zip. Guarda uno en tu carpeta Descargas y vuelve a abrir esta página.',
     'Aucun zip pour l’instant. Enregistrez-en un dans votre dossier Téléchargements, puis rouvrez cette page.', 'Noch keine Zips. Eins im Download-Ordner speichern, dann diese Seite erneut öffnen.',
     'Ancora nessuno zip. Salvane uno nella cartella Download, poi riapri questa pagina.', 'Ainda não há zips. Guarda um na pasta Transferências e abre esta página de novo.'),
)
PATH = 'Download \u203a Kodi Updates'      # a folder's path reads the same in every language


def reword(root, swaps):
    """Change the COPY's scripts/phone_strings.json the way the copy's code was changed: the English by `swaps` (android_payload's), so the
    translation is still found, and the iPhone's name in the other five columns. Every row keeps its place, because the place is the word's number (phone_words.py)."""
    table = Path(root) / 'scripts/phone_strings.json'
    rows = json.loads(table.read_text(encoding='utf-8'))
    anew = {row[0]: row for row in ANEW}
    named = lambda row: (row[0], row[6] if len(row) > 6 else '')
    kept, theirs, made = [], {named(row) for row in rows}, set()
    for row in rows:
        english = row[0]
        kept.append(row)
        for old, new in ((_chars(o), _chars(n)) for o, n in swaps):
            english = english.replace(old, new)
        # An English line that says "phone" may still have a translation that says iPhone (the Spanish one of "This stream reaches the phone slower ...").
        if english == row[0] and ('iPhone' in english or not any('iPhone' in said for said in row[1:6])):
            continue
        if english != row[0]:
            row[0] = english
            # "This iPhone" becomes "This phone", which the pages of boards 19 and 24 brought as a row of its own: that one stays, not the changed one,
            # whose place stays empty.
            if named(row) in theirs or named(row) in made:
                kept[-1] = [''] * 6
                continue
            made.add(named(row))
        if english in anew:
            row[:] = anew.pop(english)
            continue
        for column, pairs in enumerate(DEVICE, 1):
            if english == PATH:
                row[column] = PATH
                continue
            for old, new in pairs:
                row[column] = row[column].replace(old, new)
    if anew:
        raise ValueError('The phone table changed: check these Android translations (words.ANEW): %s' % sorted(anew))
    table.write_text(json.dumps(kept, ensure_ascii=False, indent=0), encoding='utf-8')


def _chars(text):
    """A swap written for source code (backslash-u) as the table holds it: the character itself."""
    return re.sub(r'\\u([0-9a-fA-F]{4})', lambda found: chr(int(found.group(1), 16)), text)


APPLE = re.compile(r'iPhone|\biOS\b|AirPlay|AirDrop|Apple TV(?!\+)|Safari|Screen Mirroring')


def check(assets):
    """Stop the build when a sentence of Android's own is missing from one of the finished app's six word lists, or a translation names an Apple thing its English does not."""
    unquote = lambda text: re.sub(r'\\(.)', lambda found: '\n' if found[1] == 'n' else found[1], text)
    wrong = []
    for column, code in enumerate(('en_gb',) + CODES):
        path = Path(assets) / 'addons/service.kodi.ios.bootstrap/resources/language' / ('resource.language.' + code) / 'strings.po'
        text = path.read_text(encoding='utf-8') if path.is_file() else ''
        said = {}
        for english, translated in re.findall(r'^msgid "(.*)"\r?\nmsgstr "(.*)"\r?$', text, re.M):
            said.setdefault(unquote(english), set()).add(unquote(translated))
        wrong += ['%s: %s' % (code, row[0]) for row in WORDS + LATER + ANEW if row[0] not in said or column and row[column] not in said[row[0]]]
        wrong += ['%s: Apple word: %s' % (code, t) for e, ts in said.items() for t in ts if APPLE.search(t) and not APPLE.search(e)]
    if wrong:
        raise ValueError('Android\'s words in the finished app: %d wrong, first %s' % (len(wrong), wrong[:5]))


def add(root):
    """Add them to the six strings.po under `root` (the Android copy, never the checkout). English stays the list's key, so its msgstr is empty."""
    english = Path(root) / FOLDER / 'resource.language.en_gb/strings.po'
    listed = english.read_text(encoding='utf-8')
    new = [row for row in WORDS + LATER if 'msgid %s\n' % _quote(row[0]) not in listed]
    for column, code in enumerate(('en_gb',) + CODES):
        path = Path(root) / FOLDER / ('resource.language.' + code) / 'strings.po'
        rows = ''.join('\nmsgctxt "#%d"\nmsgid %s\nmsgstr %s\n' % (FIRST + n, _quote(row[0]), _quote(row[column]) if column else '""') for n, row in enumerate(new))
        path.write_text(path.read_text(encoding='utf-8').rstrip('\n') + '\n' + rows, encoding='utf-8', newline='\n')
    return len(new)
