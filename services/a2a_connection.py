import os
import requests

from dotenv import load_dotenv
from azure.identity import InteractiveBrowserCredential
from urllib.parse import quote

#configuration
load_dotenv()

#A2A Connection Manager

class A2AConnetionManager:
    def __init__(self):
        self.subscription_id=os.getenv("AZURE_SUBSCRIPTION_ID")
        self.resource_group=os.getenv("AZURE_RESOURCE_GROUP")
        self.foundry_account=os.getenv("FOUNDRY_ACCOUNT_NAME")
        self.project_name=os.getenv("FOUNDRY_PROJECT_NAME")
        self.api_version="2025-04-01-preview"
        self.audience="https://ai.azure.com"
        self.credential = InteractiveBrowserCredential()

        #Azure Resource Manager scope
        self.scope = (
            "https://management.azure.com/.default"
        )

        #Foundry project connection resource URL
        self.base_url = (
            "https://management.azure.com"
            f"/subscriptions/{self.subscription_id}"
            f"/resourceGroups/{self.resource_group}"
            "/providers/Microsoft.CognitiveServices"
            f"/accounts/{self.foundry_account}"
            f"/projects/{self.project_name}"
            "/connections"
        )

        self.a2a_agents= {
            "stock-fundamentals-connection" : {
                "account" : self.foundry_account,
                "project" : self.project_name,
                "agent" : "stock-fundamentals-assistant"
            },
            "stock-price-connection" : {
                "account" : self.foundry_account,
                "project" : self.project_name,
                "agent" : "stock-price-assistant"
            },
            "stock-news-connection" : {
                "account" : self.foundry_account,
                "project" : self.project_name,
                "agent" : "stock-news-assistant"
            }
        }

    #Get Azure Access Token
    def get_access_token(self):
        token = self.credential.get_token(
            self.scope
        )

        return token.token

    #Build Target A2A Endpoint
    def build_agent_endpoint(self,agent_config):
        account = agent_config["account"]
        project = agent_config["project"]
        agent = agent_config["agent"]

        return (
            f"https://{account}.services.ai.azure.com"
            f"/api/projects/{project}"
            f"/agents/{agent}"
            "/endpoint/protocols/a2a"
        )

    #create Individual A2A Connection

    def create_connection(
            self,
            connection_name,
            agent_config
    ):
        target_endpoint=self.build_agent_endpoint(agent_config=agent_config)
        connection_url = (
            f"{self.base_url}/"
            f"{quote(connection_name,safe='')}"
            f"?api-version={self.api_version}"
        )
        # Agentic Identity authentication
        payload = {
            "name": connection_name,
            "type": (
                "Microsoft.MachineLearningServices/"
                "workspaces/connections"
            ),
            "properties": {
                "authType": "AgenticIdentityToken",
                "group": "ServicesAndApps",
                "category": "RemoteA2A",
                "target": target_endpoint,
                "audience": self.audience,
                "isSharedToAll": True,
                "sharedUserList": [],
                "Credentials": {},
                "metadata": {
                    "ApiType": "Azure"
                },
            },
        }
        headers = {
            "Authorization": (
                f"Bearer {self.get_access_token()}"
            ),
            "Content-Type": "application/json",
        }
        print(f"Creating A2A connection:{connection_name}")
        response = requests.put(
            connection_url,
            headers=headers,
            json=payload,
            timeout=60
        )
        if response.status_code not in (200,201):
            print(f"Connection creation failed: {response.text}")
            response.raise_for_status()

        result = response.json()
        print(f"Successfully created connection: {connection_name}")
        return result

    #create multipe connections
    def create_all_connections(self):
        results = {}
        for connection_name,agent_config in self.a2a_agents.items():
            try:
                result = self.create_connection(connection_name=connection_name,agent_config=agent_config)

                results[connection_name] = {
                    "status": "success",
                    "id" : result.get("id"),
                    "target" : (
                        result.get("properties",{})
                        .get("target")
                    )
                }
            except requests.exceptions.RequestException as e:
                results[connection_name] = {
                    "status" : "failed",
                    "error" : str(e)
                }
                print(f"Failed to create :{connection_name}")
        return results


#Main
def main():
    manager = A2AConnetionManager()
    try:
        results =manager.create_all_connections()
        print("===========A2A CONNECTION RESULTS==========")

        for name,result in results.items():
            print(f"Connection:{name}")
            print(f"Status: {result["status"]}")

            if result["status"] == "success":
                print(f"Connection ID: {result["id"]}")
                print(f"Target: {result["target"]}")
            else:
                print(f"Error: {result["error"]}")
        print("=========================================")
    finally:
        # manager.close()
        pass

if __name__ == "__main__":
    main()