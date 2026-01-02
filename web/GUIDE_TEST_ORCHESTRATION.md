# 🧪 Guide de Test - Système d'Orchestration SonblaAI

## ✅ Le Problème Résolu

**AVANT :** Le chatbot routait TOUS les messages (même "bonjour") vers le Contract Agent, ce qui causait des réponses inappropriées.

**MAINTENANT :** Le système classifie l'intention AVANT de router vers le bon agent.

---

## 🎯 Tests à Effectuer

### Test 1 : Salutations ✅

**Objectif :** Vérifier que les salutations ne sont PAS routées vers le Contract Agent

**Messages à tester :**
- "bonjour"
- "salut"
- "hello"
- "hi"
- "bonsoir"

**Résultat attendu :**
```
Bonjour 👋  
Je suis SonblaAI, votre assistant assurance.

Je peux vous aider avec :
📄 l'analyse de contrats  
📑 les déclarations de sinistre  
🚨 la détection de fraude  

Dites-moi simplement ce dont vous avez besoin.
```

**✅ Vérifications :**
- [ ] La réponse est instantanée
- [ ] La réponse ne mentionne PAS de contrat manquant
- [ ] La réponse présente SonblaAI et ses capacités

---

### Test 2 : Questions sur Contrat (SANS upload) ✅

**Objectif :** Vérifier que le système demande d'uploader un contrat

**Messages à tester :**
- "quelles sont les clauses de mon contrat"
- "je veux voir mon contrat"
- "quelle est la franchise"
- "comment résilier le contrat"

**Résultat attendu :**
```
📄 **Analyse de contrat**

Pour que je puisse analyser votre contrat, vous devez d'abord uploader un document PDF.

Utilisez le bouton 📎 ci-dessus pour charger votre contrat d'assurance, puis posez-moi vos questions sur :
• Les clauses et conditions
• Les garanties et exclusions
• Les franchises
• Les modalités de résiliation
• Etc.
```

**✅ Vérifications :**
- [ ] Le système détecte l'intention "contract"
- [ ] Le système demande d'uploader un PDF
- [ ] Le système ne hallucine PAS de réponse

---

### Test 3 : Questions sur Sinistres ✅

**Objectif :** Vérifier que les questions sur sinistres sont routées vers le Claim Agent

**Messages à tester :**
- "je veux déclarer un sinistre"
- "comment obtenir un remboursement"
- "ma culture a été détruite par la grêle"
- "indemnisation pour sécheresse"

**Résultat attendu :**
- Réponse guidant sur la procédure de déclaration
- Mention des informations nécessaires (date, type, description, etc.)
- Ton professionnel et utile

**✅ Vérifications :**
- [ ] Le système détecte l'intention "claim"
- [ ] La réponse guide sur la procédure
- [ ] La réponse mentionne les informations requises

---

### Test 4 : Questions sur Fraude ✅

**Objectif :** Vérifier que les questions sur fraude sont routées vers le Fraud Agent

**Messages à tester :**
- "comment détecter une fraude"
- "ce sinistre est suspect"
- "vérification d'authenticité"
- "détection de faux documents"

**Résultat attendu :**
- Explication des indicateurs de fraude
- Mention des méthodes de vérification (satellite, historique)
- Ton professionnel et factuel

**✅ Vérifications :**
- [ ] Le système détecte l'intention "fraud"
- [ ] La réponse explique la détection de fraude
- [ ] La réponse reste professionnelle

---

### Test 5 : Messages Ambigus ✅

**Objectif :** Vérifier que le système demande des clarifications

**Messages à tester :**
- "aide"
- "je ne sais pas"
- "quelle heure est-il"
- "asdfghjkl"

**Résultat attendu :**
```
Je ne suis pas sûr de comprendre votre demande. 

Votre question concerne-t-elle :
📄 Un contrat d'assurance ?
📑 Un sinistre à déclarer ou une indemnisation ?
🚨 Une suspicion de fraude ?

Précisez votre besoin et je vous aiderai avec plaisir !
```

**✅ Vérifications :**
- [ ] Le système détecte l'intention "unknown"
- [ ] Le système demande des clarifications
- [ ] Le système propose les options disponibles

---

## 🚀 Comment Tester

### Étape 1 : Ouvrir le Dashboard
1. Assurez-vous que le serveur Flask tourne : `python app.py`
2. Ouvrez votre navigateur : http://localhost:5000
3. Connectez-vous au dashboard

### Étape 2 : Ouvrir le Chatbot
1. Cliquez sur l'icône du chatbot (💬) en bas à droite
2. Le widget de chat s'ouvre

### Étape 3 : Tester les Messages
1. Tapez chaque message de test
2. Observez la réponse
3. Vérifiez qu'elle correspond au résultat attendu
4. Cochez les vérifications

---

## 📊 Logs de Débogage

Pour voir les logs de l'orchestrateur, consultez la console du serveur Flask.

Vous verrez des messages comme :
```
[Orchestrator] Intent detected: greeting
[Orchestrator] Message: bonjour

[Orchestrator] Intent detected: contract
[Orchestrator] Message: quelles sont les clauses

[Orchestrator] Routing to Claim Agent
```

---

## 🐛 Problèmes Courants

### Le chatbot ne répond pas
**Solution :** Vérifiez que le serveur Flask tourne et que l'API OpenRouter est accessible

### Les intentions sont mal détectées
**Solution :** Consultez `ai/orchestrator/intent_classifier.py` et ajustez les patterns regex

### Erreur "orchestrator is None"
**Solution :** Redémarrez le serveur Flask pour initialiser l'orchestrateur

---

## ✅ Checklist Complète

### Avant de Déployer
- [ ] Tous les tests de salutation passent
- [ ] Les questions sur contrat demandent un upload
- [ ] Les questions sur sinistres sont bien routées
- [ ] Les questions sur fraude sont bien routées
- [ ] Les messages ambigus demandent des clarifications
- [ ] Les logs montrent les bonnes intentions détectées
- [ ] Aucune erreur dans la console du serveur

### Tests Automatiques
```bash
cd web
python test_orchestrator.py
```

**Résultat attendu :**
```
Intent Classifier: ✅ PASSED (ou ~95% de réussite)
Greeting Handling: ✅ PASSED
Contract (No Upload): ✅ PASSED
```

---

## 📝 Notes

- Le système utilise des **regex patterns** pour la classification d'intention
- La classification est **déterministe** (pas de probabilités)
- L'ordre de priorité : greeting > contract > claim > fraud > unknown
- Le système est **extensible** : facile d'ajouter de nouvelles intentions

---

## 🎉 Succès !

Si tous les tests passent, le système d'orchestration fonctionne correctement ! 

Le chatbot :
- ✅ Répond correctement aux salutations
- ✅ Ne hallucine plus de réponses
- ✅ Route vers le bon agent
- ✅ Demande des clarifications si nécessaire

**Félicitations ! Votre système multi-agent est opérationnel ! 🚀**

---

**Date de création :** 2025-12-31  
**Version :** 1.0  
**Statut :** ✅ Prêt pour les tests
