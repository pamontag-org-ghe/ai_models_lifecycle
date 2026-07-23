Alcune modifiche:

Per l'evaluator manteniamoci vaghi ma lasciamo l'icona di foundry: menziona anche i prodotti
Azure AI Foundry Evaluation SDK, promptflow, DeepEval, Ragas, OpenAI Evals, LangSmith.

Ogni fase della pipeline deve essere gated

La fase 1,2,3 dovrà far uso dei coding agent per potenziare la capacità di analisi del codice sorgente e della documentazione del progetto.

Fammi due diagrammi, uno ad alto livello da executive summary ed uno dettagliato con tutte le fasi della pipeline e le tecnologie utilizzate.

Fase 1 - audit model:
Se l'utente nella documentazione del progetto ha spiegato quali modelli AI sono in uso, il sistema deve essere in grado di leggere la documentazione e capire quali modelli AI sono in uso e gestire una memoria interna dei modelli rilevati all'interno dei repository. Se non è capibile dalla documentazione deve essere in grado di leggere il codice sorgente e capire quali modelli AI sono in uso e gestire una memoria interna dei modelli rilevati all'interno dei repository. Se la memoria è presente legge la memoria (che viene aggiornata in caso di aggiornamento modello).
La memoria è gestita tramite opportuna skill che spiega come definire un template di questa memoria e che può essere modificata dall'utente nel repository. La memoria è un file di testo .md in cui sono presenti i modelli AI in uso e le versioni. La memoria è aggiornata automaticamente dal sistema quando rileva un nuovo modello AI in uso o una nuova versione di un modello AI in uso.

Fase 2 - target model:
Se il target model non esiste, il modello è troppo nuovo e non è ancora stato rilasciato ci si ferma alle fase 2. Altrimenti tramite una skill il sistema deve essere in grado di scaricare dai diversi provider i model disponibili, le loro versioni e le loro caratteristiche (parametri, prompt, SDK, client, endpoint, ecc.) e se ne necessita l'applicazione di un refactoring del codice sorgente per aggiornare le chiamate alle API del nuovo modello AI.  

Fase 3 - compatibility:
Il sistema deve essere in grado di leggere il codice sorgente e capire se la sostituzione del modello è compatibile con il codice sorgente esistente. Se non è compatibile deve essere in grado di generare un refactoring del codice sorgente per aggiornare le chiamate alle API del nuovo modello AI. Il sistema deve essere in grado di generare un report di compatibilità che spiega quali sono le incompatibilità e come risolverle. Deve essere fatto un branch separato per il refactoring del codice sorgente e deve essere generato un pull request per la revisione del codice sorgente. 

Fase 4 - golden set:
Bisogna verificare la presenza di un golden set di test e una configurazione di kpi per l'applicazione AI in corso di regression test. Se non è presente la pipeline si ferma

Fase 5 - evaluate:
Il sistema deve essere in grado di eseguire un evaluation del vecchio modello AI e del nuovo modello AI in parallelo sul golden set di test e generare un report di evaluation che spiega le differenze tra i due modelli AI e le eventuali regressioni. Il report deve essere generato in formato .md e deve essere committato nel repository. 

Fase 6 - rollout:
Il sistema deve essere in grado di eseguire un rollout del nuovo modello AI in produzione in modalità shadow, pilot e gradual. Deve essere possibile configurare i parametri di rollout (percentuale di traffico, durata, ecc.) e monitorare le performance del nuovo modello AI in produzione tramite gli strumenti di monitoring Azure.

Fase 7 - cutover:
Il sistema deve essere in grado di eseguire un cutover del nuovo modello AI in produzione e ritirare il vecchio modello AI. Deve essere possibile configurare i parametri di cutover (data, ora, ecc.) e monitorare le performance del nuovo modello AI in produzione tramite gli strumenti di monitoring Azure.


Prova a costruire anche delle pipeline di esempio per ogni fase della pipeline, con i comandi e le configurazioni necessarie per eseguire le fasi della pipeline dentro output/pipelines

--- Prompt 2

Non sono convinto dei diagrammi che hai generato. Intanto la dimensione deve entrare in una slide e i testi devono essere leggibili. 
Partiamo dal diagramma executive:
- Rimuovi il titolo blu in alto occupa spazio
- Fase 1 Detect & Assess: deve avere le icone di github e github copilot, doppia freccia se non sono necessarie modifiche deve andare verso fase 3 Evaluate, altrimenti verso fase 2 Prepare & Adapt
- Fase 2 Prepare & Adapt: deve avere le icone di github e github copilot
- Fase 3 Evaluate: deve avere le icone di foundry e di evaluation sdk, fai uscire una freccia verso azure monitor e application insights, una freccia verso fase 4 Roll out & Cut over
- Fase 4 Roll out & Cut over: deve avere le icone di azure api management
- Rimuovi powered by github enterprise, azure, foundry, evaluation sdk. Occupano spazio e non sono necessarie.
- Rimuovi la parte zero suprprise migration, occupa spazio e non è necessaria.
- Inserisci l'informazione che stiamo usando i github agentic workflow con questa icona in svg (data:image/svg+xml;base64,PD94bWwgdmVyc2lvbj0iMS4wIiBlbmNvZGluZz0iVVRGLTgiIHN0YW5kYWxvbmU9Im5vIj8+CjxzdmcKICAgdmlld0JveD0iMCAwIDI0IDI0IgogICB3aWR0aD0iMjQiCiAgIGhlaWdodD0iMjQiCiAgIHZlcnNpb249IjEuMSIKICAgaWQ9InN2ZzEiCiAgIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CiAgPHBhdGgKICAgICBkPSJNMSAzYTIgMiAwIDAgMSAyLTJoNi41YTIgMiAwIDAgMSAyIDJ2Ni41YTIgMiAwIDAgMS0yIDJIN3Y0LjA2M0M3IDE2LjM1NSA3LjY0NCAxNyA4LjQzOCAxN0gxMi41di0yLjVhMiAyIDAgMCAxIDItMkgyMWEyIDIgMCAwIDEgMiAyVjIxYTIgMiAwIDAgMS0yIDJoLTYuNWEyIDIgMCAwIDEtMi0ydi0yLjVIOC40MzdBMi45MzkgMi45MzkgMCAwIDEgNS41IDE1LjU2MlYxMS41SDNhMiAyIDAgMCAxLTItMlptMi0uNWEuNS41IDAgMCAwLS41LjV2Ni41YS41LjUgMCAwIDAgLjUuNWg2LjVhLjUuNSAwIDAgMCAuNS0uNVYzYS41LjUgMCAwIDAtLjUtLjVaTTE0LjUgMTRhLjUuNSAwIDAgMC0uNS41VjIxYS41LjUgMCAwIDAgLjUuNUgyMWEuNS41IDAgMCAwIC41LS41di02LjVhLjUuNSAwIDAgMC0uNS0uNVoiCiAgICAgaWQ9InBhdGgxIgogICAgIHN0eWxlPSJmaWxsOiMwMTA0MDk7ZmlsbC1vcGFjaXR5OjEiIC8+CiAgPHBhdGgKICAgICBkPSJtIDE3LjE0MzQ1NywzLjE1MDA2OCBjIDAuMDgzMTYsLTAuMjIyMzgwNSAwLjQwNTgyMywtMC4yMjIwODUzIDAuNDg5Mjg1LDAgbCAwLjU4MDAwNCwxLjU0NDg2NTQgYSAxLjc2Mjk5NTYsMS43MTk0NjY1IDAgMCAwIDEuMDQ5MzI5LDEuMDIzNDIxIGwgMS41ODM2NzIsMC41NjU2ODQxIGMgMC4yMjgzMTMsMC4wODExMDcgMC4yMjgzMTMsMC4zOTU4MDI2IDAsMC40NzcyMDM4IGwgLTEuNTgzNjcyLDAuNTY1Njg0IGEgMS43NjI5OTU2LDEuNzE5NDY2NSAwIDAgMCAtMS4wNDkzMjksMS4wMjM0MjEgbCAtMC41ODAwMDQsMS41NDQ1NzAyIGMgLTAuMDgzNDYsMC4yMjI2NzU1IC0wLjQwNjEyNSwwLjIyMjY3NTUgLTAuNDg5Mjg1LDAgTCAxNi41NjM0NTIsOC4zNTAzNDczIGEgMS43NjI5OTU2LDEuNzE5NDY2NSAwIDAgMCAtMS4wNDkzMjksLTEuMDIzNDIxIGwgLTEuNTgzOTc1LC0wLjU2NTY4NCBjIC0wLjIyNzcwNywtMC4wODEzOTUgLTAuMjI4MDA5LC0wLjM5NTgwMTYgMCwtMC40NzcyMDM4IGwgMS41ODM5NzUsLTAuNTY1Njg0MSBhIDEuNzYyOTk1NiwxLjcxOTQ2NjUgMCAwIDAgMS4wNDkzMjksLTEuMDIzNDIxIHogbSAtMC4xNTI3MTIsMS42OTc2NDE2IGEgMi4yMTg0MTA4LDIuMTYzNjM3MyAwIDAgMSAtMS4zMTk5NzgsMS4yODczODc1IGwgLTEuMDg1OTIxLDAuMzg3NTQzMyAxLjA4NTkyMSwwLjM4NzgzODQgYSAyLjIxNzUwMzYsMi4xNjI3NTI2IDAgMCAxIDEuMzE5OTc4LDEuMjg3Mzg3NiBsIDAuMzk3MzU0LDEuMDU4NTE5NCAwLjM5NzY1NywtMS4wNTg1MTk0IEEgMi4yMTY1OTY0LDIuMTYxODY3NyAwIDAgMSAxOS4xMDU3MzUsNi45MTA0Nzg4IEwgMjAuMTkxMDUxLDYuNTIyNjQwNCAxOS4xMDU3MzUsNi4xMzUwOTcxIEEgMi4yMTc1MDM2LDIuMTYyNzUyNiAwIDAgMSAxNy43ODU3NTYsNC44NDc3MDk2IEwgMTcuMzg4MDk5LDMuNzg4NjAwNCBaIgogICAgIGlkPSJwYXRoMS05IgogICAgIHN0eWxlPSJmaWxsOiNjMDZlZmY7ZmlsbC1vcGFjaXR5OjE7c3Ryb2tlOiNjMDZlZmY7c3Ryb2tlLXdpZHRoOjAuNzE2Nzg2O3N0cm9rZS1vcGFjaXR5OjEiIC8+Cjwvc3ZnPgo=)
- Utilizza i servizi Microsoft + GitHub: Azure AI Foundry, Azure API Management, Azure Monitor, Application Insights, GitHub Copilot, GitHub Agentic Workflows, GitHub Actions. Fai si che i blocchi del flusso facciano riferimento a questi oggetti


--- Prompt 3
L'icona di github copilot è sbagliata. Fai riferimento a questo png assets\github-copilot.png

Diagramma executive: taglia lo spazio bianco a destra, riduci il testo di github agentic workflow rimuovendo scheduled and every phase is gated. Fai un contenitore che racchiude le 4 fasi e in alto a sinistra c'è l'icona di github agentic workflow - orchestrated by github agentic workflow on github actions.

Parliamo ora del diagramma detailed. Bisogna risparmiare spazio perchè deve entrare in una slide. Rimuovi il titolo blu in alto occupa spazio. Rimuovi tutto lo spazio bianco in eccesso.
Troppe informazioni sulla parte github enterprise. 
La parte centrale deve essere il diagramma di flusso in 7 fasi. Il diagramma è triggerato da un agentic workflow orchestrator. 
Ogni fase fa riferimento ad un agentic workflow specifico. 
Devi spiegare che il motore degli agentic workflow è github copilot facendo una freccia verso l'icona relativa.
Per ogni fase devi far partire una freccia verso l'icona del servizio Microsoft + GitHub utilizzato per quella fase. Rimuovi key vault ed entra id, è un dettaglio troppo tecnico.

-- Prompt 4

Perfetto, dobbiamo correggere il detailed summary
- Si può saltare dalla fase 2 alla fase 4 se non sono necessarie modifiche al codice sorgente. In questo caso la fase 3 viene saltata e si va direttamente alla fase 4.
- Blocco 2 - target il model catalog non è solo azure ma potrebbe essere anche anthropic, mistral, openai, gemini. Trovi le icone dentro assets per i 4 provider.
- Rimuovi la scritta agentic workflow viola è ridondante
- Una freccia dal nodo compatibility verso github copilot per spiegare che il codice viene rifatorizzato da un coding agent.
- 5 evaluate - freccia verso anche altri strumenti di evaluation come promptflow, deepeval, ragas, openai evals, langsmith. 
- esplicitare meglio i gate con delle frecce e cosa fa passare al prossimo gate, per i gate rossi un flusso che porta ad un blocco che spiega il motivo del blocco e che apre un issue.

-- Prompt 5

Fai una copia del diagramma detailed in v2

Nel diagramma detailed nel blocco evaluate dobbiamo far partire delle frecce che vadano a fornire delle metriche per valutare i seguenti KPI

| KPI | Measurement Method | Recommended Azure Service |
|-----|------------------|--------------------------|
| Latency & Throughput | Custom telemetry metrics | Azure Monitor |
| Load & Capacity | Load testing, concurrency simulations | Azure Load Testing |
| Output Quality | Automated evaluation frameworks | Azure AI Foundry Evaluations |
| Cost per Token | Financial analysis | Azure Cost Management |

Nel blocco evaluate aggiungere l'informazione llm-judge gpt 5.x come strumento di valutazione dei modelli AI.

Nel blocco target va rinominato target and deploy e aggiungere le seguenti informazioni riassunte:
Deploy new Azure OpenAI model as a canary: To mitigate capacity constraints, consider deploying your canary model in a separate Azure subscription. This approach provides access to a fresh set of regional quotas, improving the chances of successful provisioning

blocco 3: compatibility --> una freccia verso un blocco che assume che ci sia una strategia di testing per generare un dataset o usare gli agenti di github copilot per crearne una

blocco 5: evaluate - parallel old vs new - generate dataset - evaluate - commit reports 

-- Prompt 6

Ok dobbiamo testare tutta questa strategia. Ecco quello che farò:
- Ho creato un repository su github enterprise per il quale andare a committare questa roba. Questo repository dovrà poi implementare la pipeline con gli agentic workflow.
- Voglio creare una applicazione con un workflow agentico (se usi tecnologie MS concentrati su microsoft agent framework, hai la skill installata) che esegua una attività ripetibile di reasoning complicata e che deve calcolare un risultato. Esempio: dati 50 documenti mock (che dovrai generare tu) con contenuti di testo e tabelle non strutturati deve estrarre delle informazioni fondamentali di difficile comprensione e restituire un output in formato .json su cosa ha estratto. Inventa un esempio di contenuto dei documenti mock e quali informazioni deve estrarre.
- hai un file .env dove hai gli endpoint per un foundry e testare l'applicazione. Il modello di partenza è gpt-4.1 (name: gpt-4.1-gs). Il modello di arrivo dovrai desumerlo dalla pipeline
- L'autenticazione dovrà essere per forza in defaultazurecredential (entra id authentication). Le api key sono disabilitate.
- Una volta generato lo script di test devi fare il commit nel repository e creare il workflow agentico che esegue la strategia definita in ai-model-lifecycle-detailed-v2.png
