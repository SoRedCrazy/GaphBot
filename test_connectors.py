"""
Script de test des connecteurs - Debug
"""
import requests
import json
from config import *
from connectors import ProxmoxConnector, DokployConnector, SynologyConnector

def test_proxmox():
    print("\n" + "="*60)
    print("🖥️  TEST PROXMOX (nouveau connector)")
    print("="*60)
    try:
        conn = ProxmoxConnector(PROXMOX_HOST, PROXMOX_USER, PROXMOX_PASSWORD, PROXMOX_VERIFY_SSL)
        if conn.connect():
            print(f"✅ Connecté!")
            metrics = conn.get_node_metrics()
            if metrics:
                print(f"📊 Node: {metrics['node']}")
                print(f"📊 CPU: {metrics['cpu']['usage_percent']}% ({metrics['cpu']['cores']} cœurs)")
                print(f"📊 RAM: {metrics['memory']['used_human']} / {metrics['memory']['total_human']} ({metrics['memory']['used_percent']}%)")
                print(f"📊 Uptime: {metrics['uptime_human']}")
                print(f"📊 Disques: {len(metrics['disks'])}")
                print(f"📊 Réseau: {len(metrics['network'])} interfaces")
                
                # Test VMs
                vms = conn.get_vms()
                if vms:
                    print(f"📊 VMs: {vms['running_vms']}/{vms['total_vms']} running")
                    print(f"📊 LXCs: {vms['running_lxc']}/{vms['total_lxc']} running")
                    for vm in vms['vms'][:3]:
                        print(f"   🖥️  {vm['name']} (ID:{vm['id']}) - {vm['status']}")
                    for lxc in vms['lxc_containers'][:3]:
                        print(f"   📦 {lxc['name']} (ID:{lxc['id']}) - {lxc['status']}")
            else:
                print("❌ Métriques: None")
        else:
            print(f"❌ Connexion: {conn.last_error}")
    except Exception as e:
        print(f"❌ ERREUR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

def test_dokploy():
    print("\n" + "="*60)
    print("🚀 TEST DOKPLOY (investigation auth)")
    print("="*60)
    try:
        session = requests.Session()
        
        # Essayer login avec API key comme password
        print("🔍 Test 1: Login avec API key comme password")
        try:
            resp = session.post(
                f"{DOKPLOY_HOST}/api/auth/login",
                json={"apiKey": DOKPLOY_API_KEY},
                timeout=5,
                verify=False
            )
            print(f"   Status: {resp.status_code}")
            if resp.status_code == 200:
                print(f"   Data: {resp.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # Essayer avec cookie
        print("🔍 Test 2: API key comme cookie")
        try:
            resp = session.get(
                f"{DOKPLOY_HOST}/api/projects",
                cookies={"token": DOKPLOY_API_KEY},
                timeout=5,
                verify=False
            )
            print(f"   Status: {resp.status_code}")
            if resp.status_code == 200:
                print(f"   Data: {resp.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # Essayer avec Authorization: ApiKey
        print("🔍 Test 3: Authorization: ApiKey {key}")
        try:
            resp = session.get(
                f"{DOKPLOY_HOST}/api/projects",
                headers={"Authorization": f"ApiKey {DOKPLOY_API_KEY}"},
                timeout=5,
                verify=False
            )
            print(f"   Status: {resp.status_code}")
            if resp.status_code == 200:
                print(f"   Data: {resp.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # Essayer avec x-dokploy-key
        print("🔍 Test 4: x-dokploy-key header")
        try:
            resp = session.get(
                f"{DOKPLOY_HOST}/api/projects",
                headers={"x-dokploy-key": DOKPLOY_API_KEY},
                timeout=5,
                verify=False
            )
            print(f"   Status: {resp.status_code}")
            if resp.status_code == 200:
                print(f"   Data: {resp.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # Essayer avec query param
        print("🔍 Test 5: Query param api_key")
        try:
            resp = session.get(
                f"{DOKPLOY_HOST}/api/projects?api_key={DOKPLOY_API_KEY}",
                timeout=5,
                verify=False
            )
            print(f"   Status: {resp.status_code}")
            if resp.status_code == 200:
                print(f"   Data: {resp.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # Essayer avec query param token
        print("🔍 Test 6: Query param token")
        try:
            resp = session.get(
                f"{DOKPLOY_HOST}/api/projects?token={DOKPLOY_API_KEY}",
                timeout=5,
                verify=False
            )
            print(f"   Status: {resp.status_code}")
            if resp.status_code == 200:
                print(f"   Data: {resp.text[:200]}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # Tester le nouveau connector
        print("\n🔍 Test 7: Nouveau connector Dokploy")
        conn = DokployConnector(DOKPLOY_HOST, DOKPLOY_API_KEY)
        if conn.connect():
            print(f"✅ Connecté!")
            metrics = conn.get_server_metrics()
            if metrics:
                print(f"📊 Apps: {metrics['apps']['total']}")
                print(f"📊 Containers: {metrics['containers']['total']}")
        else:
            print(f"❌ Connexion: {conn.last_error}")
            
    except Exception as e:
        print(f"❌ ERREUR: {type(e).__name__}: {e}")

def test_synology():
    print("\n" + "="*60)
    print("🏠 TEST SYNOLOGY (nouveau connector)")
    print("="*60)
    try:
        conn = SynologyConnector(SYNOLOGY_HOST, SYNOLOGY_USER, SYNOLOGY_PASSWORD)
        if conn.connect():
            print(f"✅ Connecté!")
            metrics = conn.get_system_metrics()
            if metrics:
                if "info" in metrics:
                    print(f"📊 Model: {metrics['info']['model']}")
                    print(f"📊 Version: {metrics['info']['version']}")
                if "cpu" in metrics:
                    print(f"📊 CPU: {metrics['cpu']['usage_percent']}%")
                    print(f"📊 Load: {metrics['cpu']['load_1m']}")
                if "memory" in metrics:
                    print(f"📊 RAM: {metrics['memory']['used_human']} / {metrics['memory']['total_human']} ({metrics['memory']['used_percent']}%)")
                if "uptime" in metrics:
                    print(f"📊 Uptime: {metrics['uptime']['human']}")
                if "storage" in metrics:
                    print(f"📊 Volumes: {metrics['storage']['total_volumes']}")
                    print(f"📊 Disques: {metrics['storage']['total_disks']}")
                if "temperature" in metrics:
                    print(f"📊 Temp Max: {metrics['temperature']['max_temp']}°C")
                if "network" in metrics:
                    for iface in metrics['network']['interfaces'][:2]:
                        print(f"📊 Réseau: {iface['name']} - {iface['ip']}")
            else:
                print("❌ Métriques: None")
        else:
            print(f"❌ Connexion: {conn.last_error}")
    except Exception as e:
        print(f"❌ ERREUR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("🧪 Test des connecteurs (version corrigée)")
    print("="*60)
    
    test_proxmox()
    test_dokploy()
    test_synology()
    
    print("\n" + "="*60)
    print("🧪 Tests terminés")
