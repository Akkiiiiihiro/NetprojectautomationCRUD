
from flask import Flask, render_template, request
from netmiko import ConnectHandler
import yaml
import ipaddress

app = Flask(__name__)

with open("devices.yaml", "r") as file:
    inventory = yaml.safe_load(file)

routers = inventory["routers"]


def validate_loopback(loopback_number, ip_address=None, subnet_mask=None):

    if not loopback_number or not loopback_number.isdigit():
        raise ValueError("Loopback number must be numeric.")

    if int(loopback_number) > 2147483647:
        raise ValueError("Invalid loopback number.")

    if ip_address is not None:
        try:
            ipaddress.IPv4Address(ip_address)
        except ValueError:
            raise ValueError("Invalid IP address.")

    if subnet_mask is not None:
        try:
            ipaddress.IPv4Network(f"0.0.0.0/{subnet_mask}")
        except ValueError:
            raise ValueError("Invalid subnet mask.")


def connect_router(selected_router):

    if selected_router not in routers:
        raise ValueError("Please select a valid router.")

    router_device = routers[selected_router].copy()

    router_device.update({
        "timeout": 30,
        "conn_timeout": 30,
        "auth_timeout": 30,
        "banner_timeout": 30,
        "fast_cli": False
    })

    net_connect = ConnectHandler(**router_device)
    net_connect.enable()

    return net_connect


def interface_exists(net_connect, loopback_number):

    output = net_connect.send_command(
        f"show ip interface brief | include Loopback{loopback_number}",
        read_timeout=30
    )

    return bool(output.strip())


def configure_router(net_connect, commands):

    net_connect.send_command_timing("conf t")

    output = net_connect.send_config_set(
        commands,
        enter_config_mode=False,
        exit_config_mode=False
    )

    net_connect.send_command_timing("end")

    return output


def save_router_config(net_connect):
    net_connect.save_config()


@app.route("/", methods=["GET", "POST"])
def index():

    results = {}
    error = None
    success = None

    selected_router = ""
    selected_action = "read"

    if request.method == "POST":

        selected_router = request.form.get("router", "")
        selected_action = request.form.get("action", "read")

        net_connect = None

        try:

            if selected_router not in routers:
                raise ValueError("Please select a valid router.")

            if selected_action not in ["create", "read", "update", "delete"]:
                raise ValueError("Invalid CRUD operation.")

            net_connect = connect_router(selected_router)

            # READ OPERATION
            if selected_action == "read":

                commands = [
                    "show running-config",
                    "show ip interface brief",
                    "show version"
                ]

                for cmd in commands:
                    results[cmd] = net_connect.send_command(
                        cmd,
                        read_timeout=30
                    )

                success = "Router information retrieved successfully."

            # CREATE OPERATION
            elif selected_action == "create":

                loopback_number = request.form.get("loopback_number", "")
                ip_address = request.form.get("ip_address", "")
                subnet_mask = request.form.get("subnet_mask", "")

                validate_loopback(
                    loopback_number,
                    ip_address,
                    subnet_mask
                )

                if interface_exists(net_connect, loopback_number):
                    raise ValueError(
                        f"Loopback{loopback_number} already exists."
                    )

                commands = [
                    f"interface Loopback{loopback_number}",
                    f"ip address {ip_address} {subnet_mask}",
                    "no shutdown"
                ]

                results["CREATE"] = configure_router(
                    net_connect,
                    commands
                )

                save_router_config(net_connect)

                results["CREATE VERIFICATION"] = net_connect.send_command(
                    f"show ip interface brief | include Loopback{loopback_number}",
                    read_timeout=30
                )

                if not results["CREATE VERIFICATION"].strip():
                    raise ValueError(
                        "Loopback creation could not be verified."
                    )

                success = "Loopback interface created successfully."

            # UPDATE OPERATION
            elif selected_action == "update":

                loopback_number = request.form.get("loopback_number", "")
                ip_address = request.form.get("ip_address", "")
                subnet_mask = request.form.get("subnet_mask", "")

                validate_loopback(
                    loopback_number,
                    ip_address,
                    subnet_mask
                )

                if not interface_exists(net_connect, loopback_number):
                    raise ValueError(
                        f"Loopback{loopback_number} does not exist."
                    )

                commands = [
                    f"interface Loopback{loopback_number}",
                    f"ip address {ip_address} {subnet_mask}",
                    "no shutdown"
                ]

                results["UPDATE"] = configure_router(
                    net_connect,
                    commands
                )

                save_router_config(net_connect)

                results["UPDATE VERIFICATION"] = net_connect.send_command(
                    f"show ip interface brief | include Loopback{loopback_number}",
                    read_timeout=30
                )

                success = "Loopback interface updated successfully."

            # DELETE OPERATION
            elif selected_action == "delete":

                loopback_number = request.form.get("loopback_number", "")

                validate_loopback(loopback_number)

                if not interface_exists(net_connect, loopback_number):
                    raise ValueError(
                        f"Loopback{loopback_number} does not exist."
                    )

                commands = [
                    f"no interface Loopback{loopback_number}"
                ]

                results["DELETE"] = configure_router(
                    net_connect,
                    commands
                )

                save_router_config(net_connect)

                verification = net_connect.send_command(
                    f"show ip interface brief | include Loopback{loopback_number}",
                    read_timeout=30
                )

                if not verification.strip():
                    results["DELETE VERIFICATION"] = (
                        f"Loopback{loopback_number} successfully removed."
                    )
                else:
                    results["DELETE VERIFICATION"] = verification

                success = "Loopback interface deleted successfully."

        except ValueError as e:
            error = str(e)

        except Exception as e:
            error = f"Operation failed: {e}"

        finally:

            if net_connect:
                try:
                    net_connect.disconnect()
                except Exception:
                    pass

    return render_template(
        "index.html",
        results=results,
        error=error,
        success=success,
        routers=routers,
        selected_router=selected_router,
        selected_action=selected_action
    )


if __name__ == "__main__":
    app.run(debug=True)
