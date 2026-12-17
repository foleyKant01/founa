from config.db import db
from model.founa import *
from flask import request, current_app
from datetime import datetime
from helpers.commandestatuslog import *
import random
from services.fcm_service import send_push_notification


def GetTellerForNewCommande():
    try:
        login_activities = (ActivityLog.query.filter(ActivityLog.actions == "connexion").order_by(ActivityLog.created_date.desc()).all())
        if not login_activities:
            return None
        teller_uids = []
        for activity in login_activities:
            if activity.user not in teller_uids:
                teller_uids.append(activity.user)
        if not teller_uids:
            return None
        tellers = (Teller.query.filter(Teller.uid.in_(teller_uids)).all())
        if not tellers:
            return None
        teller_data = []
        for teller in tellers:
            nombre_commandes = Commande.query.filter_by(teller_id=teller.uid).count()
            derniere_connexion = (ActivityLog.query.filter(ActivityLog.user == teller.uid,ActivityLog.actions == "connexion").order_by(ActivityLog.created_date.desc()).first())
            if derniere_connexion:
                teller_data.append({
                    "teller": teller,
                    "nombre_commandes": nombre_commandes,
                    "derniere_connexion": derniere_connexion.created_date
                })
        if not teller_data:
            return None
        teller_data.sort(
            key=lambda x: (
                x["derniere_connexion"],
                x["nombre_commandes"]
            ),
            reverse=True
        )
        return teller_data[0]["teller"].uid
    except Exception as e:
        print("Erreur sélection Teller :", str(e))
        return None
    
    
def AttribuerUneCommande():
    try:
        data = request.json
        commande_id = data.get('commande_id')
        if not commande_id:
            return {
                "status": "error",
                "message": "commande_id est requis"
            }, 400
        single_commande = Commande.query.filter_by(commande_id=commande_id).first()
        if not single_commande:
            return {
                "status": "error",
                "message": "Commande introuvable"
            }, 404
        teller = GetTellerForNewCommande()
        if not teller:
            return {
                "status": "error",
                "message": "Aucun teller disponible"
            }, 404
        single_commande.teller_id = teller
        status_log = CommandeStatusLog(commande_id=single_commande.commande_id,status_commande=single_commande.statut,teller_id=teller.uid)
        db.session.add(status_log)
        db.session.commit()
        return {
            "status": "success",
            "message": "Commande attribuée avec succès",
            "commande": {
                "commande_id": single_commande.commande_id,
                "teller_id": teller.uid,
                "teller_name": teller.fullname,
                "statut": single_commande.statut
            }
        }, 200
    except Exception as e:
        db.session.rollback()
        return {
            "status": "error",
            "message": str(e)
        }, 500
        
        
def AttribuerCommandes():
    try:
        commandes_sans_teller = (Commande.query.filter((Commande.teller_id == None) | (Commande.teller_id == "")).all())
        if not commandes_sans_teller:
            return {
                "status": "success",
                "message": "Toutes les commandes sont déjà attribuées.",
                "nombre_attribuees": 0,
                "commandes": []
            }, 200
        commandes_attribuees = []
        for commande in commandes_sans_teller:
            teller_uid = GetTellerForNewCommande()
            if not teller_uid:
                break
            commande.teller_id = teller_uid
            status_log = CommandeStatusLog(commande_id=commande.commande_id, status_commande=commande.statut, teller_id=teller_uid)
            db.session.add(status_log)
            commandes_attribuees.append({
                "commande_id": commande.commande_id,
                "teller_id": teller_uid,
                "statut": commande.statut
            })
        db.session.commit()
        return {
            "status": "success",
            "message": "Commandes attribuées avec succès",
            "nombre_attribuees": len(commandes_attribuees),
            "commandes": commandes_attribuees
        }, 200
    except Exception as e:
        db.session.rollback()
        return {
            "status": "error",
            "message": str(e)
        }, 500


def generate_order_id():
    date_part = datetime.datetime.now().strftime("%Y%m%d")
    random_part = random.randint(100, 999)
    return f"COM{date_part}{random_part}"


def CreateCommande():
    try:
        data = request.json
        client_id = data.get('client_id')
        produit_id = data.get('produit_id')
        quantite = data.get('quantite')
        details = data.get('details')
        if not client_id or not produit_id or not quantite:
            return {"status": "error", "message": "client_id, produit_id et quantite sont requis"}, 400
        client = Client.query.filter_by(uid=client_id).first()
        produit = Produit.query.filter_by(uid=produit_id).first()
        if not client:
            return {"status": "error", "message": "Client introuvable"}, 404
        if not produit:
            return {"status": "error", "message": "Produit introuvable"}, 404
        prix_total = float(produit.prix_vente) * int(quantite)
        teller_id = GetTellerForNewCommande()
        commande = Commande(
            commande_id=generate_order_id(),
            client_id=client_id,
            produit_id=produit_id, 
            quantite=quantite,
            details=details,
            prix_total=prix_total,
            teller_id=teller_id,
            statut="Initier",
            view="1"
        )
        send_push_notification(
            user_uid=teller_id,
            user_type="teller",
            title="Nouvelle commande",
            body=f"Une nouvelle commande {commande.commande_id} vient d'être créée.",
            data={
                "type": "new_order",
                "commande_id": commande.commande_id,
                "url": "https://founa.ci/teller/orders"
            }
        )
        db.session.add(commande)
        db.session.commit()
        return {
            "status": "success",
            "message": "Commande créée avec succès",
            "commande": {
                "id": commande.id,
                "commande_id": commande.commande_id,
                "client_id": commande.client_id,
                "produit_id": commande.produit_id,
                "details": commande.details,
                "quantite": commande.quantite,
                "prix_total": commande.prix_total, 
                "statut": commande.statut,
                "teller_id": teller_id
            }
        }, 201
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500


def GetAllCommandes():
    try:
        commandes = Commande.query.all()
        result = []
        for c in commandes:
            result.append({
                "commande_id": c.commande_id,
                "client_id": c.client_id,
                "client": {
                    "uid": c.client.uid if c.client else None,
                    "nom": c.client.fullname if c.client else "",
                    "email": c.client.email if c.client else "",
                    "phone": c.client.phone if c.client else ""
                },
                "produit_id": c.produit_id,
                "produit": {
                    "uid": c.produit.uid if c.produit else None,
                    "nom": c.produit.nom if c.produit else ""
                },
                "quantite": c.quantite,
                "prix_total": c.prix_total,
                "statut": c.statut,
                "details": c.details,
                "teller_id": c.teller_id,
                "cout_envoie_maritime": c.cout_envoie_maritime,
                "cout_envoie_aérienne": c.cout_envoie_aérienne,
                "option_envoie": c.option_envoie,
                "created_date": (c.created_date.isoformat() if c.created_date else None),
                "updated_date": (c.updated_date.isoformat() if c.updated_date else None)
            })
        return {
            "status": "success",
            "commandes": result
        }, 200
    except Exception as e:
        print("Erreur GetAllCommandes :", str(e))
        return {
            "status": "error",
            "message": str(e)
        }, 500
        
    
def GetAllCommandeByClient():
    try:
        data = request.json or {}
        client_id = (data.get("client_id") or "").strip()
        if not client_id:
            return {
                "status": "error",
                "message": "client_id manquant",
                "commandes": []
            }, 400
        all_commande = (Commande.query.filter_by(client_id=client_id).order_by(Commande.created_date.desc()).all())
        result = []
        for c in all_commande:
            single_product = (Produit.query.filter_by(uid=c.produit_id).first())
            if not single_product:
                result.append({
                    "commande_id": c.commande_id,
                    "produit_id": c.produit_id,
                    "nom": "Produit indisponible",
                    "quantite": c.quantite,
                    "prix_total": c.prix_total,
                    "statut": c.statut,
                    "details": c.details,
                    "view": c.view,
                    "created_date": (
                        str(c.created_date)
                        if c.created_date
                        else None
                    ),
                    "updated_date": (
                        str(c.updated_date)
                        if c.updated_date
                        else None
                    ),
                })
                continue
            result.append({
                "commande_id": c.commande_id,
                "nom": single_product.nom,
                "quantite": c.quantite,
                "prix_total": c.prix_total,
                "statut": c.statut,
                "details": c.details,
                "view": c.view,
                "created_date": (str(c.created_date) if c.created_date else None),
                "updated_date": (str(c.updated_date) if c.updated_date else None),
            })
        return {
            "status": "success",
            "nombre": len(result),
            "commandes": result
        }, 200
    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "commandes": []
        }, 500
    
    
def GetAllCommandeByTeller():
    try:
        teller_id = request.json.get("teller_id")
        if not teller_id:
            return {
                "status": "error",
                "message": "teller_id requis"
            }, 400
        all_commande = Commande.query.filter_by(teller_id=teller_id).all()
        if not all_commande:
            return {
                "status": "success",
                "commandes": []
            }, 200
        result = []
        for c in all_commande:
            result.append({
                "commande_id": c.commande_id,
                "client": {
                    "nom": c.client.fullname,
                    "uid": c.client.uid, 
                    "phone": c.client.phone,
                    "status": c.client.status,
                },
                "produit": {
                    "produit_id": c.produit.uid,
                },
                "quantite": c.quantite,
                "prix_total": c.prix_total,
                "statut": c.statut,
                "customer_review": c.customer_review,
                "created_date": str(c.created_date),
                "updated_date": str(c.updated_date),
            })
        return {
            "status": "success",
            "commandes": result
        }, 200
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }, 500


def GetSingleCommande():
    try:
        data = request.json or {}
        commande_id = data.get("commande_id")
        if not commande_id:
            return {
                "status": "error",
                "message": "commande_id est obligatoire"
            }, 400
        single_commande = Commande.query.filter_by(commande_id=commande_id).first()
        single_webhook = Webhook.query.filter_by(reference=commande_id).first()
        if not single_webhook:
            return {
                "status": "error",
                "message": "Webhook introuvable"
            }, 404
            
        if not single_commande:
            return {
                "status": "error",
                "message": "Commande introuvable"
            }, 404
        single_product = Produit.query.filter_by(uid=single_commande.produit_id).first()
        if not single_product:
            return {
                "status": "error",
                "message": "Produit de la commande introuvable"
            }, 404
        single_client = Client.query.filter_by(uid=single_commande.client_id).first()
        if not single_client:
            return {
                "status": "error",
                "message": "Client de la commande introuvable"
            }, 404
        single_commande.view = "0"
        db.session.commit()
        return {
            "status": "success",
            "commande": {
                "commande_id": single_commande.commande_id,
                "nom": single_product.nom,
                "images": single_product.images,
                "quantite": single_commande.quantite,
                "prix_total": single_commande.prix_total,
                "statut": single_commande.statut,
                "details": single_commande.details,
                "code_promo": single_client.code_promo,
                "status_code_promo": single_client.status_code_promo,
                "option_envoie": single_commande.option_envoie,
                "cout_envoie_maritime": single_commande.cout_envoie_maritime,
                "temps_envoie_maritime": single_commande.temps_envoie_maritime,
                "cout_envoie_aérienne": single_commande.cout_envoie_aérienne,
                "temps_envoie_aérienne": single_commande.temps_envoie_aérienne,
                "view": single_commande.view,
                "payment_date": str(single_webhook.executed_at),
                "created_date": str(single_commande.created_date),
                "updated_date": str(single_commande.updated_date),
            }
        }, 200
    except Exception as e:
        db.session.rollback()
        return {
            "status": "error",
            "message": str(e)
        }, 500
        
        
def GetSingleCommandeForSuccessPage():
    try:
        data = request.json or {}
        commande_id = data.get("commande_id")
        if not commande_id:
            return {
                "status": "error",
                "message": "commande_id est obligatoire"
            }, 400
        single_commande = Commande.query.filter_by(commande_id=commande_id).first()
        if not single_commande:
            return {
                "status": "error",
                "message": "Commande introuvable"
            }, 404
        single_product = Produit.query.filter_by(uid=single_commande.produit_id).first()
        if not single_product:
            return {
                "status": "error",
                "message": "Produit de la commande introuvable"
            }, 404
        db.session.commit()
        return {
            "status": "success",
            "commande": {
                "commande_id": single_commande.commande_id,
                "nom": single_product.nom,
                "images": single_product.images,
                "quantite": single_commande.quantite,
                "prix_total": single_commande.prix_total,
                "statut": single_commande.statut,
                "details": single_commande.details,
                "option_envoie": single_commande.option_envoie,
                "cout_envoie_maritime": single_commande.cout_envoie_maritime,
                "temps_envoie_maritime": single_commande.temps_envoie_maritime,
                "cout_envoie_aérienne": single_commande.cout_envoie_aérienne,
                "temps_envoie_aérienne": single_commande.temps_envoie_aérienne,
                "view": single_commande.view,
                "created_date": str(single_commande.created_date),
                "updated_date": str(single_commande.updated_date),
            }
        }, 200
    except Exception as e:
        db.session.rollback()
        return {
            "status": "error",
            "message": str(e)
        }, 500


def UpdateCommande():
    try:
        data = request.json or {}

        if not isinstance(data, dict):
            return {
                "status": "error",
                "message": "Les données doivent être un objet JSON."
            }, 400

        commande_id = data.get("commande_id")

        if not isinstance(commande_id, str) or not commande_id.strip():
            return {
                "status": "error",
                "message": "commande_id est obligatoire"
            }, 400

        update_commande = Commande.query.filter_by(
            commande_id=commande_id.strip()
        ).first()

        if not update_commande:
            return {
                "status": "error",
                "message": "Commande introuvable"
            }, 404

        def contient_information(value):
            if value is None:
                return False

            if isinstance(value, str):
                return bool(value.strip())

            return True

        # Préparer les changements avant de modifier la commande.
        changements = {}

        champs_texte = [
            "statut",
            "details",
            "customer_review",
            "temps_envoie_maritime",
            "temps_envoie_aérienne",
        ]

        for champ in champs_texte:
            valeur = data.get(champ)

            if not contient_information(valeur):
                continue

            if not isinstance(valeur, str):
                return {
                    "status": "error",
                    "message": f"Le champ {champ} doit contenir du texte."
                }, 400

            changements[champ] = valeur.strip()

        champs_montant = [
            "cout_envoie_maritime",
            "cout_envoie_aérienne",
        ]

        for champ in champs_montant:
            valeur = data.get(champ)

            if not contient_information(valeur):
                continue

            try:
                if isinstance(valeur, bool):
                    raise ValueError()

                montant = float(valeur)

                # Refuser les montants négatifs, NaN et infinis.
                if not (0 <= montant < float("inf")):
                    raise ValueError()

                changements[champ] = montant

            except (TypeError, ValueError, OverflowError):
                return {
                    "status": "error",
                    "message": (
                        f"Le champ {champ} doit être un montant "
                        "valide supérieur ou égal à zéro."
                    )
                }, 400

        # Écarter également les valeurs identiques aux anciennes.
        changements = {
            champ: valeur
            for champ, valeur in changements.items()
            if getattr(update_commande, champ) != valeur
        }

        if not changements:
            return {
                "status": "success",
                "message": "Aucune modification à enregistrer.",
                "commande": {
                    "commande_id": update_commande.commande_id,
                    "statut": update_commande.statut
                }
            }, 200

        for champ, valeur in changements.items():
            setattr(update_commande, champ, valeur)

        update_commande.view = "1"
        update_commande.updated_date = datetime.datetime.now()

        db.session.commit()

        send_push_notification(
            user_uid=update_commande.client_id,
            user_type="user",
            title="Mise à jour de votre commande",
            body=(
                f"Votre commande {update_commande.commande_id} "
                f"est maintenant : {update_commande.statut}"
            ),
            data={
                "type": "order_status",
                "commande_id": update_commande.commande_id,
                "statut": update_commande.statut,
                "url": "https://founa.ci/orders"
            }
        )

        log_response = CreateCommandeStatusLog({
            "commande_id": update_commande.commande_id,
            "statut": update_commande.statut,
            "teller_id": update_commande.teller_id
        })

        if isinstance(log_response, tuple):
            log_data, log_status = log_response
        else:
            log_data = log_response
            log_status = 200

        if log_status >= 400:
            return {
                "status": "error",
                "message": (
                    "Commande mise à jour, mais erreur "
                    "lors de la création du log."
                ),
                "commande": {
                    "commande_id": update_commande.commande_id,
                    "statut": update_commande.statut
                },
                "commande_status_log": log_data
            }, 500

        return {
            "status": "success",
            "message": "Commande mise à jour",
            "commande": {
                "commande_id": update_commande.commande_id,
                "statut": update_commande.statut,
                "details": update_commande.details,
                "customer_review": update_commande.customer_review,
                "cout_envoie_maritime": (
                    update_commande.cout_envoie_maritime
                ),
                "cout_envoie_aérienne": (
                    update_commande.cout_envoie_aérienne
                ),
                "temps_envoie_maritime": (
                    update_commande.temps_envoie_maritime
                ),
                "temps_envoie_aérienne": (
                    update_commande.temps_envoie_aérienne
                ),
                "view": update_commande.view
            },
            "commande_status_log": log_data
        }, 200

    except Exception as e:
        db.session.rollback()

        return {
            "status": "error",
            "message": str(e)
        }, 500
    
    
def OptionEnvoie():
    try:
        data = request.json
        commande_id = data.get('commande_id')
        option_envoie = data.get('option_envoie')
        update_commande = Commande.query.filter_by(commande_id=commande_id).first()
        if not update_commande:
            return {
                "status": "error",
                "message": "Commande introuvable"
            }, 404
        update_commande.option_envoie = option_envoie
        update_commande.updated_date = datetime.datetime.now()
        db.session.commit()
        return {
            "status": "success",
            "message": "Commande mise à jour"
        }, 200
    except Exception as e:
        db.session.rollback()
        return {
            "status": "error",
            "message": str(e)
        }, 500
    
    
def DeleteExpiredCommandes():
    import datetime
    try:
        limite_date = (datetime.datetime.utcnow()- datetime.timedelta(days=7))
        commandes = Commande.query.filter(Commande.statut == "Valider",Commande.created_date <= limite_date).all()
        nombre_supprime = len(commandes)
        for commande in commandes:
            CommandeStatusLog.query.filter_by(commande_id=commande.commande_id).delete(synchronize_session=False)
            db.session.delete(commande)
        db.session.commit()
        return {
            "success": True,
            "message": (
                f"{nombre_supprime} commande(s) expirée(s) supprimée(s)"
            ),
            "deleted_count": nombre_supprime
        }
    except Exception as e:
        db.session.rollback()
        return {
            "success": False,
            "message": (
                "Erreur lors de la suppression "
                "des commandes expirées"
            ),
            "error": str(e)
        }
        
        
def DeleteCommande():
    try:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return {
                "success": False,
                "status": "error",
                "message": "Un objet JSON est requis"
            }, 400
        commande_id = data.get("commande_id")
        if not isinstance(commande_id, str) or not commande_id.strip():
            return {
                "success": False,
                "status": "error",
                "message": "commande_id est obligatoire"
            }, 400
        commande_id = commande_id.strip()
        single_commande = Commande.query.filter_by(
            commande_id=commande_id
        ).first()
        if not single_commande:
            return {
                "success": False,
                "status": "error",
                "message": "Commande introuvable"
            }, 404
        statuts_autorises = ("Initier", "Prise en charge", "Valider")
        if single_commande.statut not in statuts_autorises:
            return {
                "success": False,
                "status": "error",
                "message": (
                    "Seules les commandes aux statuts Initier, "
                    "Prise en charge ou Valider peuvent être supprimées."
                )
            }, 400
        CommandeStatusLog.query.filter_by(
            commande_id=commande_id
        ).delete(synchronize_session=False)
        db.session.delete(single_commande)
        db.session.commit()
        return {
            "success": True,
            "status": "success",
            "message": "Commande et historiques supprimés avec succès.",
            "commande_id": commande_id,
            "deleted_count": 1
        }, 200
    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Erreur lors de la suppression de la commande"
        )
        return {
            "success": False,
            "status": "error",
            "message": "Une erreur est survenue lors de la suppression."
        }, 500