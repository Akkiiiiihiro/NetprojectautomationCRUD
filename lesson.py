from netmiko import ConnectHandler
router_device = {
    'device_type': 'cisco_ios_telnet',
    'ip': '192.168.10.58   ',
    'port': 32770,
    'username': 'admin',
    'password': 'eve123',
    'secret': 'eve123',
}


try:
    print("Connecting to the router...")
    net_connect = ConnectHandler(**router_device)
    net_connect.enable()
    commands_to_run = [
        "show running-config",
        "show ip interface brief",
        "show version",
    ]
    for cmd in commands_to_run:
        print(f"\nExecuting command: {cmd} ---")
        output = net_connect.send_command(cmd)
        print(output)


    net_connect.disconnect()
    print("\nDisconnected successfully.")
except Exception as e:
    print(f"Connection failed: {e}")