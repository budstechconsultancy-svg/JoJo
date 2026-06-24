"""
Assistant Module for Jojo AI Voice Assistant.
Wraps the Google Gemini Client using the official google-genai SDK.
Handles strict database constraints, CRUD operations, and response generation.
"""

import os
import re
import json
import time
import threading
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from typing import Dict, Any
import config

class GeminiAPIKeyError(Exception):
    pass

class GeminiRequestError(Exception):
    pass


class ClassificationParams(BaseModel):
    PatientID: str = Field(default="", description="Patient ID if edit or delete or read")
    Name: str = Field(default="", description="Patient name if add or edit")
    Age: int = Field(default=0, description="Patient age if add or edit")
    Gender: str = Field(default="", description="Patient gender if add or edit")
    BloodGroup: str = Field(default="", description="Patient blood group if add or edit")
    Contact: str = Field(default="", description="Patient contact number if add or edit")
    Diagnosis: str = Field(default="", description="Patient diagnosis if add or edit")
    SearchKey: str = Field(default="", description="Search query string if read/search action")

class ClassificationResult(BaseModel):
    action: str = Field(description="one of 'add', 'edit', 'delete', 'read', 'general_query'")
    params: ClassificationParams = Field(default_factory=ClassificationParams, description="extracted parameters")
    is_related_to_db: bool = Field(description="True if related to database/patients/diagnoses")
    is_greeting_or_chit_chat: bool = Field(description="True if greeting, farewell, or chit-chat")


class AIAssistant:
    def __init__(self):
        # Initialize Gemini Client
        if not config.GEMINI_API_KEY.strip():
            self.gemini_client = None
        else:
            try:
                self.gemini_client = genai.Client(api_key=config.GEMINI_API_KEY)
            except Exception:
                self.gemini_client = None

        self.load_database()

    def verify_pin(self, pin: str) -> bool:
        """Validates staff security PIN for HIPAA compliance."""
        return pin == config.STAFF_PIN

    def sync_to_cloud_emr(self):
        """Simulates cloud database synchronization in a background thread."""
        print("[EMR Sync] Initializing connection to remote Cloud EMR server...")
        def perform_sync():
            try:
                time.sleep(1.0)
                print("[EMR Sync] Transmitting JSON modifications successfully. System fully synchronized with Cloud EMR.")
            except Exception as e:
                print(f"[EMR Sync] Cloud synchronization failed: {e}")
        sync_thread = threading.Thread(target=perform_sync, daemon=True)
        sync_thread.start()

    def load_database(self):
        """Loads database from disk or initializes defaults."""
        self.database_content = {
            "database_name": "Jojo Medical Records Database",
            "patients": []
        }
        database_path = os.path.abspath(config.DATABASE_FILE)
        if os.path.exists(database_path):
            try:
                with open(database_path, "r", encoding="utf-8") as f:
                    self.database_content = json.load(f)
                print(f"[Assistant] Loaded database from {database_path}")
            except Exception as e:
                print(f"[Assistant] Error reading database: {e}. Starting fresh.")
        else:
            # Create a default database on first run
            self.database_content = {
                "database_name": "Jojo Medical Records Database",
                "patients": [
                    {"PatientID": "P001", "Name": "Arun Kumar", "Age": 32, "Gender": "Male", "BloodGroup": "B+", "Contact": "9876543210", "Diagnosis": "Viral Fever"},
                    {"PatientID": "P002", "Name": "Priya S", "Age": 28, "Gender": "Female", "BloodGroup": "O+", "Contact": "9876543211", "Diagnosis": "Migraine"},
                    {"PatientID": "P003", "Name": "Ravi K", "Age": 45, "Gender": "Male", "BloodGroup": "A+", "Contact": "9876543212", "Diagnosis": "Hyppertension"},
                    {"PatientID": "P004", "Name": "Divya R", "Age": 37, "Gender": "Female", "BloodGroup": "AB+", "Contact": "9876543213", "Diagnosis": "Diabetes Type 2"},
                    {"PatientID": "P005", "Name": "Karthik M", "Age": 52, "Gender": "Male", "BloodGroup": "O-", "Contact": "9876543214", "Diagnosis": "Chest Pain"}
                ]
            }
            self.save_database()

    def save_database(self):
        """Saves current database state to disk and pushes changes to simulated EMR cloud."""
        database_path = os.path.abspath(config.DATABASE_FILE)
        try:
            with open(database_path, "w", encoding="utf-8") as f:
                json.dump(self.database_content, f, indent=2, ensure_ascii=False)
            if config.EMR_SYNC_SIMULATOR:
                self.sync_to_cloud_emr()
        except Exception as e:
            print(f"[Assistant] Error writing database: {e}")

    # =====================================================================
    # Local CRUD Handlers
    # =====================================================================

    def _generate_next_id(self) -> str:
        """Finds the maximum patient ID and increments it sequentially."""
        patients = self.database_content.get("patients", [])
        if not patients:
            return "P001"
        max_id = 0
        for p in patients:
            pid = p.get("PatientID", "P000")
            digits = re.findall(r'\d+', pid)
            if digits:
                max_id = max(max_id, int(digits[0]))
        return f"P{max_id + 1:03d}"

    def db_add_patient(self, name: str, age: int, gender: str, blood_group: str, contact: str, diagnosis: str) -> dict:
        new_id = self._generate_next_id()
        patient = {
            "PatientID": new_id,
            "Name": name,
            "Age": int(age) if age else 0,
            "Gender": gender,
            "BloodGroup": blood_group,
            "Contact": contact,
            "Diagnosis": diagnosis
        }
        self.database_content["patients"].append(patient)
        self.save_database()
        return patient

    def db_edit_patient(self, patient_id: str, updates: dict) -> dict:
        for p in self.database_content["patients"]:
            if p["PatientID"].upper() == patient_id.upper():
                for key, val in updates.items():
                    if key in ["Name", "Age", "Gender", "BloodGroup", "Contact", "Diagnosis"]:
                        if key == "Age" and val is not None:
                            p[key] = int(val)
                        else:
                            p[key] = val
                self.save_database()
                return p
        return {}

    def db_delete_patient(self, patient_id: str) -> bool:
        initial_count = len(self.database_content["patients"])
        self.database_content["patients"] = [
            p for p in self.database_content["patients"] if p["PatientID"].upper() != patient_id.upper()
        ]
        if len(self.database_content["patients"]) < initial_count:
            self.save_database()
            return True
        return False

    def db_fetch_patient(self, identifier: str) -> list:
        """Searches patient by ID, Name, or Diagnosis."""
        results = []
        clean_id = str(identifier).upper()
        for p in self.database_content["patients"]:
            if (p["PatientID"].upper() == clean_id or 
                clean_id in p["Name"].upper() or 
                clean_id in p["Diagnosis"].upper()):
                results.append(p)
        return results

    # =====================================================================
    # Main Query Processor with LLM Classification & Generation
    # =====================================================================

    def generate_response(self, user_prompt: str, state_callback=None, current_emotion="Neutral") -> str:
        """
        Determines query intent, enforces off-topic restrictions, performs DB updates,
        and uses Google Gemini to describe results or answer medical queries.
        """
        if self.gemini_client is None or not config.GEMINI_API_KEY.strip():
            print("[Assistant] API Key missing. Falling back to local offline parser.")
            return self.offline_parse(user_prompt)

        if state_callback:
            state_callback("Analyzing...")

        # 1. Ask model to classify query intent and relevance in JSON using response_schema
        classification_prompt = (
            f"Analyze the user request and determine its intent and relevance.\n\n"
            f"User request: \"{user_prompt}\"\n\n"
            f"Active Patient Database Context:\n"
            f"{json.dumps(self.database_content, indent=2)}\n\n"
            "Classify this request into a valid JSON object matching the schema. Follow these rules:\n"
            "1. Set `is_related_to_db` to True if the query asks about, refers to, or is related to patients, database CRUD actions, "
            "OR any of the diagnoses/medical conditions in the database (Viral Fever, Migraine, Hypertension, Diabetes Type 2, Chest Pain), "
            "including their symptoms, definitions, hints, causes, treatments, or information, even if misspelled (e.g. 'migrain' for Migraine, 'hypertension' for Hyppertension).\n"
            "2. Set `is_greeting_or_chit_chat` to True if the query is a greeting, farewell, or simple day-to-day conversation.\n"
            "3. Set both to False for general off-topic queries (e.g., questions about capital cities, coding, cooking, etc.).\n"
            "4. Correct spelling errors in parameters (e.g., if user searches for 'migrain', identify 'Migraine' as the SearchKey)."
        )

        try:
            response = self.gemini_client.models.generate_content(
                model=config.GEMINI_MODEL,
                contents=classification_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ClassificationResult,
                    temperature=0.0
                )
            )
            intent = json.loads(response.text.strip())
        except Exception as e:
            print(f"[Assistant] Classification failed: {e}. Falling back to offline parser.")
            return self.offline_parse(user_prompt)

        # 2. Check strict off-topic database bounds
        if not intent.get("is_related_to_db", False) and not intent.get("is_greeting_or_chit_chat", False):
            return "I am programmed to only assist with patient-database-related inquiries."

        action = intent.get("action", "general_query")
        params = intent.get("params", {})

        # 3. Handle local database changes (CRUD)
        db_result_msg = ""
        
        if action == "add":
            if state_callback:
                state_callback("Adding Patient...")
            new_p = self.db_add_patient(
                name=params.get("Name", "Unknown"),
                age=params.get("Age"),
                gender=params.get("Gender", "Unknown"),
                blood_group=params.get("BloodGroup", "Unknown"),
                contact=params.get("Contact", "Unknown"),
                diagnosis=params.get("Diagnosis", "Unknown")
            )
            db_result_msg = f"Patient record created. Details: ID {new_p['PatientID']}, Name {new_p['Name']}, Diagnosis {new_p['Diagnosis']}."
            
        elif action == "delete":
            if state_callback:
                state_callback("Deleting Record...")
            pid = params.get("PatientID", "")
            success = self.db_delete_patient(pid)
            if success:
                db_result_msg = f"Patient record {pid} has been deleted successfully."
            else:
                db_result_msg = f"Failed to delete patient record. Patient ID {pid} was not found in the database."

        elif action == "edit":
            if state_callback:
                state_callback("Editing Record...")
            pid = params.get("PatientID", "")
            updated_p = self.db_edit_patient(pid, params)
            if updated_p:
                db_result_msg = f"Patient record {pid} updated successfully."
            else:
                db_result_msg = f"Failed to edit patient record. Patient ID {pid} was not found."

        elif action == "read":
            if state_callback:
                state_callback("Fetching Records...")
            key = params.get("SearchKey", "")
            results = self.db_fetch_patient(key)
            if results:
                db_result_msg = f"Search matched {len(results)} patient(s): " + json.dumps(results)
            else:
                db_result_msg = f"No patient records matched the query: {key}."

        # 4. Invoke Gemini with Grounding/Context to describe result or answer medical details
        if state_callback:
            state_callback("Thinking...")

        # System Instruction setting Jojo's strict role and medical calm tone
        system_instruction = (
            "You are a sweet, calm, and highly professional AI medical assistant named Jojo. "
            "You are speaking to doctors, nurses, or patients in a hospital or clinic environment. "
            "Your speech must be natural, clear, detailed, and complete. Optimized to be read aloud (no bullet points, asterisks, or formulas).\n\n"
            f"=== CURRENT PATIENT DATABASE ===\n"
            f"{json.dumps(self.database_content, indent=2)}\n\n"
            f"=== PATIENT'S DETECTED EMOTION ===\n"
            f"The patient's current expression is analyzed as: {current_emotion}.\n"
            "Incorporate this state subtly to sound empathetic and calm (e.g. if Sad/Angry, speak extra gently).\n\n"
            "=== BEHAVIOR GUIDELINES ===\n"
            "1. You must only talk about things related to the patients, their diagnoses (Viral Fever, Migraine, Hypertension, Diabetes, Chest Pain), or respond to greetings, farewells, and polite day-to-day conversation.\n"
            "2. If describing a CRUD action, confirm the success based on the DB result context provided.\n"
            "3. If a general question is asked about a disease or condition in the database (e.g., 'What are treatments for Migraine?'), "
            "answer it using search grounding context but speak conversationally. Never use formatting signs.\n"
            "4. Always provide comprehensive, full, and detailed descriptions. Do not truncate or keep answers too short or incomplete. Give full complete explanations."
        )

        prompt_with_context = user_prompt
        if db_result_msg:
            prompt_with_context = (
                f"The local database executed the action and returned:\n{db_result_msg}\n\n"
                f"User request: {user_prompt}\n"
                f"Please formulate a warm, direct spoken response explaining what was done."
            )

        try:
            response = self.gemini_client.models.generate_content(
                model=config.GEMINI_MODEL,
                contents=prompt_with_context,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    max_output_tokens=1000,
                    temperature=0.3
                )
            )
            reply = response.text
            if not reply:
                raise GeminiRequestError("Received empty text content from Gemini.")
            return reply.strip()

        except Exception as e:
            print(f"[Assistant] Generation/Connection failure: {e}. Falling back to offline parser.")
            return self.offline_parse(user_prompt)

    def offline_parse(self, query: str) -> str:
        """
        Local regex-based fallback keyword parser to process database operations
        when internet or Gemini API is offline.
        """
        query_lower = query.lower().strip()
        
        # 1. ADD Patient
        # Match pattern: "add patient <name>, <age>, <gender>, <blood_group>, <contact>, <diagnosis>"
        add_match = re.search(r'add\s+patient\s+([^,]+),\s*(\d+),\s*([^,]+),\s*([^,]+),\s*([^,]+),\s*([^,]+)', query_lower, re.IGNORECASE)
        if add_match:
            name, age, gender, bg, contact, diag = [x.strip().title() for x in add_match.groups()]
            contact = add_match.group(5).strip()
            new_p = self.db_add_patient(name, int(age), gender, bg, contact, diag)
            return f"[Offline Mode] Patient record created successfully. Assigned ID: {new_p['PatientID']}. Name: {new_p['Name']}, Diagnosis: {new_p['Diagnosis']}."

        # 2. DELETE Patient
        del_match = re.search(r'(delete|remove)\s+patient\s+(p\d+)', query_lower, re.IGNORECASE)
        if del_match:
            pid = del_match.group(2).upper()
            success = self.db_delete_patient(pid)
            if success:
                return f"[Offline Mode] Patient record {pid} has been deleted successfully."
            else:
                return f"[Offline Mode] Failed to delete record. Patient ID {pid} was not found."

        # 3. EDIT Patient
        edit_match = re.search(r'edit\s+patient\s+(p\d+)\s+(name|age|gender|bloodgroup|contact|diagnosis)\s+(.+)', query_lower, re.IGNORECASE)
        if edit_match:
            pid = edit_match.group(1).upper()
            field = edit_match.group(2).lower()
            val = edit_match.group(3).strip()
            
            field_map = {
                "name": "Name",
                "age": "Age",
                "gender": "Gender",
                "bloodgroup": "BloodGroup",
                "contact": "Contact",
                "diagnosis": "Diagnosis"
            }
            db_field = field_map[field]
            
            updates = {db_field: int(val) if db_field == "Age" else val}
            updated_p = self.db_edit_patient(pid, updates)
            if updated_p:
                return f"[Offline Mode] Patient record {pid} updated successfully. Field '{db_field}' set to '{val}'."
            else:
                return f"[Offline Mode] Failed to edit patient record. Patient ID {pid} not found."

        # 4. READ/SEARCH Patient
        read_match = re.search(r'(show|find|who is|search|read)\s+(?:patient\s+)?([a-z0-9\s+-]+)', query_lower, re.IGNORECASE)
        if read_match:
            key = read_match.group(2).strip()
            results = self.db_fetch_patient(key)
            if results:
                formatted_results = []
                for p in results:
                    formatted_results.append(
                        f"ID: {p['PatientID']}, Name: {p['Name']}, Age: {p['Age']}, Gender: {p['Gender']}, "
                        f"Blood: {p['BloodGroup']}, Contact: {p['Contact']}, Diagnosis: {p['Diagnosis']}"
                    )
                return f"[Offline Mode] Found {len(results)} matching records:\n" + "\n".join(formatted_results)
            else:
                return f"[Offline Mode] No patient records matched the query: '{key}'."

        return "[Offline Mode] Offline keyword command not recognized. Please use queries like: 'show patient [ID/Name]', 'add patient [Name, Age, Gender, BloodGroup, Contact, Diagnosis]', 'delete patient [ID]'."
