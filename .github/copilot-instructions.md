# Implementazione di una pipeline per il lifecycle dei modelli AI

Lo scopo di questa attività è costruire una pipeline di GenAI Ops per il lifecycle dei modelli AI. Il problema spiegato nel file /assets/Slide2.jpg è che i modelli AI hanno un ciclo di vita di retirement che va gestito dal giorno 1 dello sviluppo di una soluzione AI. 

# Output da produrre

E' necessario produrre:
- un diagramma architetturale della pipeline con tecnologie Azure/MS/Github che mostri come sia possibile gestire il ciclo end-to-end per accompagnare l'utente nella migrazione da un modello LLM AI e la sua versione vicino al retirement ad un modello LLM AI più recente con una finestra di supportabilità più ampia. Devi produrre un diagramma drawio ed esportarlo in formato .png. Puoi usare la skill drawio-mcp-diagramming
- Devi produrre un file .md che spieghi il flusso del diagramma archietturale della pipeline e come le tecnologie Azure/MS/Github siano integrate per gestire il ciclo di vita dei modelli AI. Il file .md non deve superare una pagina. Deve andare dritto al punto. Questo documento rappresenterà le note di una slide pptx che descrive il diagramma di cui sopra
- Devi produrre un file .md che spieghi come implementare questa pipeline, i requisiti necessari, le tecnologie da utilizzare e come configurare le varie componenti. 
- TUTTI I CONTENUTI DEVONO ESSERE IN LINGUA INGLESE.

# Riferimenti

Parti da questi riferimenti ma eseguire una deep research web search per trovare ulteriori riferimenti e documentazione tecnica aggiornata.

agent-evaluators:
https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/agent-evaluators
agentic-workflows:
https://github.github.com/gh-aw/introduction/overview/
evaluators-overview:
https://learn.microsoft.com/en-us/azure/foundry/concepts/built-in-evaluators

# Matrice dei casi di test da considerare

Espandi queste informazioni con una deep research web search.

Matrice dei Casi di Test per la Validazione di un Nuovo ModelloLa validazione deve coprire quattro macro-aree: Qualità Semantica, Robustezza Strutturale, Prestazioni Operative e Sicurezza/Allineamento.
1. Qualità Semantica e Accuratezza (Regression Test): Il rischio principale è la regressione: il modello nuovo potrebbe essere globalmente migliore, ma peggiore sul tuo caso d'uso specifico.
- Groundedness e Allucinazioni (per RAG): Verificare che il nuovo modello utilizzi solo il contesto fornito e non inventi informazioni. Il nuovo modello potrebbe essere più propenso a "presumere" dettagli non presenti nel testo. 
- Rilevanza della Risposta: Controllare che il modello risponda direttamente alla domanda dell'utente senza perdersi in preamboli o dettagli inutili (cambiamento dello stile di scrittura).
- Accuratezza del Ragionamento (Reasoning): Se la tua applicazione esegue logica complessa, calcoli matematici o classificazione in categorie, devi testare la stabilità della logica decisionale.
2. Robustezza Strutturale e Integrità del Codice (Sintassi): I modelli aggiornati cambiano spesso il modo in cui seguono le istruzioni di formattazione (Instruction Following).
- Aderenza allo Schema (JSON/XML): Se la tua applicazione si aspetta un output JSON strutturato, devi testare che il nuovo modello rispetti rigorosamente lo schema richiesto (es. chiavi mancanti, formattazione errata).
- Chiamate a Funzioni (Function Calling / Tool Use): Testare se il modello seleziona correttamente lo strumento giusto al momento giusto e se popola i parametri della funzione con il tipo di dato corretto (stringa, intero, ecc.).- - Sensibilità ai Prompt (Prompt Drift): Un prompt ottimizzato per il vecchio modello potrebbe performare male sul nuovo. Devi validare se il nuovo modello richiede modifiche alle istruzioni di sistema (System Prompts).
3. Prestazioni Operative e Limiti Infrastrutturali: Un modello più recente potrebbe avere comportamenti di rete e di calcolo differenti.
- Latenza e Time-to-First-Token (TTFT): Misurare se il nuovo modello rallenta l'esperienza utente. Spesso i modelli più complessi hanno una latenza di risposta iniziale più alta.
- Conteggio e Consumo dei Token: Modelli diversi usano tokenizer diversi. Lo stesso testo di input/output potrebbe generare un numero maggiore di token sul nuovo modello, erodendo i limiti di quota (Rate Limits / TPM - Tokens Per Minute) o aumentando i costi inaspettatamente.
- Gestione del Contesto Lungo: Se la tua applicazione sfrutta finestre di contesto ampie (es. 32k o 128k token), devi testare il fenomeno del "Lost in the Middle": il nuovo modello riesce davvero a recuperare le informazioni poste al centro di un lungo testo?
4. Sicurezza, Allineamento e Localizzazione: I filtri di sicurezza nativi dei provider cambiano costantemente tra le generazioni di modelli.
- Falsi Positivi dei Filtri di Sicurezza (Over-refusal): I modelli più recenti sono spesso "iper-allineati". Potrebbero rifiutarsi di rispondere a domande legittime aziendali perché scambiate erroneamente per violazioni della policy (es. analizzare dati finanziari confidenziali contrassegnati come "sensibili").
- Vulnerabilità al Jailbreak: Verificare che il nuovo modello non sia più vulnerabile a tecniche di prompt injection rispetto al precedente.
- Stabilità Linguistica (Localizzazione): Se la tua applicazione è in italiano, devi testare che il modello mantenga la stessa qualità grammaticale, naturalezza e comprensione delle sfumature locali, senza "americanismi" o traduzioni letterali.
⚙️ Come Strutturare la Pipeline di Validazione (Workflow): Per automatizzare questo processo e non renderlo un lavoro manuale insostenibile, la pipeline di GenAIOps deve seguire questi step:

[Dataset di Test (Golden Dataset)] 
              │
              ▼
[Esecuzione in Parallelo (Modello Vecchio vs Modello Nuovo)]
              │
              ▼
[Valutazione Automatica (LLM-as-a-Judge / Metriche Hard)]
              │
              ▼
[Analisi delle Devianze e Approvazione / Shadow Deployment]

1. Creazione del "Golden Dataset": Mantieni un set statico di almeno 100-500 coppie storiche di [Input Utente, Contesto, Risposta Attesa NATIVA]. Questo dataset deve rappresentare tutti i casi limite (edge cases) reali riscontrati in produzione.
2. Test in Parallelo (A/B Testing Offline): La pipeline invia lo stesso dataset sia al modello in dismissione sia al nuovo modello.Valutazione tramite LLM-as-a-Judge: Utilizza strumenti di valutazione automatica (come Promptfoo o DeepEval). Un modello terzo più potente (es. GPT-4o o Claude 3.5 Sonnet) analizza l'output del nuovo modello confrontandolo con quello vecchio e assegna un punteggio matematico su metriche come Aderenza al JSON, Correttezza Semantica e Tossicità.
3. Shadow Deployment (Test in Produzione): Prima dello switch definitivo, devia il 10% del traffico reale di produzione verso il nuovo modello in modalità "ombra" (Shadow). L'utente riceve la risposta del vecchio modello, ma tu registri e analizzi come avrebbe risposto il nuovo modello su dati live.

# Matrice della tipologia della classificazione

Espandi queste informazioni con una deep research web search

1. Per i Chatbot (Built-in Quality & Style)
Azure mette a disposizione valutatori basati su LLM-as-a-judge e metriche linguistiche tradizionali:
- CoherenceEvaluator & FluencyEvaluator: Tracciano la fluidità e la continuità logica del testo generato.
- Azure OpenAI Graders (AzureOpenAILabelGrader): Permettono di configurare un modello "giudice" per verificare la sottomissione a uno stile specifico o linee guida personalizzate.
- Risk and Safety Evaluators: Controllano in automatico vulnerabilità a Indirect Attack, Hate/Unfairness o Violence.
2. Per i Sistemi RAG (Built-in RAG Metrics)
Foundry ha un modulo preconfigurato che implementa esattamente la logica della RAG Triad:
- GroundednessEvaluator & GroundednessPro: Misurano quanto la risposta sia fedele esclusivamente al contesto fornito.
- RelevanceEvaluator: Valuta la pertinenza della risposta rispetto alla richiesta iniziale dell'utente.
- DocumentRetrievalEvaluator / RetrievalEvaluator: Analizzano la qualità della fase di recupero calcolando la precisione semantica dei chunk estratti dal database vettoriale.
3. Per la Business Automation (Agentic Evaluators)Per i flussi di automazione complessi e multi-step, Azure AI Foundry include strumenti specifici per gli agenti:
- ToolCallAccuracyEvaluator: Valuta se l'LLM ha selezionato i tool (API) corretti, nell'ordine esatto e inserendo i giusti parametri.
- TaskAdherenceEvaluator: Verifica se l'agente sta rispettando le istruzioni del sistema e i vincoli operativi.
- String Checker Grader (AzureOpenAIStringCheckGrader): Ideale per i test di sintassi deterministici. Permette di convalidare regole regex e asserzioni di testo per verificare la corretta chiusura di schemi strutturati (es. JSON o XML) senza dipendere da un giudice AI.
4. Metriche Cross-Project (Infrastrutturali)Grazie all'integrazione nativa con Azure Monitor Application Insights, durante ogni esecuzione della pipeline di valutazione vengono catturati in tempo reale:
- Target Tokens: Il conteggio esatto dei token consumati dal modello sotto test.
- Latenza e Tracing: La visualizzazione dettagliata dei singoli passaggi della chiamata per misurare le variazioni di tempo causate dal cambio modello.

# Requisiti principali

1. La pipeline deve essere eseguita da un repository Github Enterprise attraverso una github action. Valutare l'utilizzo di Github Agentic Worflow se semplifica determinate operazioni: https://github.github.com/gh-aw/introduction/overview/
2. Devi utilizzare solo risorse Microsoft e Github. No risorse di terze parti.
3. Valida l'utilizzo dell'AI all'interno della pipeline per capire che modelli sta utilizzando il progetto e per capire quale modello è quello sostituibile. La pipeline deve essere in grado di fare un check automatico dei modelli AI utilizzati e capire se sono vicini al retirement o meno.
4. La pipeline viene eseguita regolarmente per validare i modelli AI in produzione e il modello AI sostitutivo. Deve essere in grado di generare un report automatico con i risultati dei test. Il report deve essere salvato in un repository Github e deve essere accessibile agli stakeholder del progetto.
5. Se la sostituzione del modello AI prevede la necessità di modificare l'accesso alle API causa nuovi endpoint o protocolli di comunicazione verso il nuovo modello, la pipeline tramite gli agenti di github copilot deve essere in grado di:
- Staccare un branch ed eseguire una modifica del codice sorgente per aggiornare le chiamate alle API del nuovo modello AI.
- Eseguire un test automatico per validare che le nuove chiamate alle API funzionino correttamente.
- Testare che il nuovo modello AI risponda correttamente alle chiamate API e che le risposte siano coerenti con le aspettative.
- Documentare le modifiche fatte
6. Prevedere nell'archiettura la presenza di monitoring attraverso application insights per monitorare latenza e consumi
7. Devi classificare le tipologie di evaluation che potrebbero presentarsi in base al tipo di applicazione e fornire le strategie
8. Evalutation di vecchia applicazione con vecchio modello AI e nuovo modello AI in parallelo per capire le differenze e le eventuali regressioni
