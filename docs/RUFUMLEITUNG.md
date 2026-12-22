# Rufumleitung

Die Rufumleitung leitet einen eingehenden Anruf an eine andere Nummer (zum Beispiel ein Handy) weiter, wenn im Haus niemand abnimmt.

## Einrichten

In der Integration (Konfigurieren) oder im Dashboard "Telefon":

1. Zielnummer eintragen (mit Ortsvorwahl, im Ausland mit 00 beginnen).
2. Wartezeit in Sekunden wählen: So lange klingeln die Telefone im Haus, bevor umgeleitet wird.
3. Schalter "Rufumleitung" einschalten.

## Wichtig: Dafür braucht der Anschluss zwei Leitungen

Der eingehende Anruf bleibt während der Umleitung bestehen und belegt eine Leitung. Der Anruf zum Ziel braucht eine zweite Leitung (Sprachkanal) beim Anbieter.

- Hat der Anschluss nur **eine Leitung** (bei Deutsche Glasfaser im Standardtarif der Fall), lehnt der Anbieter die Umleitung mit "Besetzt" ab. Der Anrufer hört dann erst Freizeichen und danach zwei Töne, und die Verbindung wird getrennt.
- Mit **zwei Leitungen** (beim Anbieter oft als Zusatzoption buchbar) sollte die Umleitung funktionieren. Das ist bei Deutsche Glasfaser bisher nicht getestet.
- Eine Umleitung, die der **Anbieter selbst** ausführt (im Kundenportal oder in der Anbieter-App), braucht keine zweite Leitung.

## Alternative ohne zweite Leitung

Lege für das Handy eine eigene Nebenstelle an (zum Beispiel mit Linphone). Sie klingelt gleichzeitig mit den anderen Telefonen und braucht keine Umleitung.

Für unterwegs gilt Fernzugriff (VPN oder SIP über TLS), der noch geplant ist.

## Technik (für Neugierige)

Die Anlage sendet beim Umleiten die eigene Rufnummer als Absender und eine `Diversion`-Kennung (Umleitung). Getestet mit Deutsche Glasfaser: Der Anbieter nimmt den Anruf zunächst an (Freizeichen) und meldet dann 486 "Busy Here". Die Ursache ist die belegte Leitung.
