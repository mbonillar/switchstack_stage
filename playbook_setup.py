# /usr/bin/env python3
from os import system, popen, path
import re
import getpass
import yaml
import sys


class ScriptMenu:
    user_option = False

    @staticmethod
    def main_menu(main_options):
        print("\nSetup your Routing Staging Ansible Enviroment")
        print("=============================================")
        print("Which method are you using to stage routers?")
        print("[1] InsecureFTP")
        print("[2] SCP")
        print("=============================================\n")
        user_selection = input("Enter your selection: ")
        if user_selection in main_options:
            return main_options[user_selection]
        else:
            return False

    @staticmethod
    def menu():
        main_options = {"1": FTPupload.get_info,
                        "2": SCPupload.get_info}
        while not ScriptMenu.user_option:
            ScriptMenu.user_option = ScriptMenu.main_menu(main_options)
            if ScriptMenu.user_option:
                break
            else:
                print(f"\nYou chose an Invalid option...")
                print("Press ENTER and try again")
                input()
                system('clear')
        ScriptMenu.user_option()

    @staticmethod
    def ask_user(message, private=False):
        """Ask user for information to be used by Ansible automation"""
        user_input = False
        while not user_input:
            if private:
                user_input = getpass.getpass(message)
            else:
                user_input = input(message)
        return user_input.strip()


class BMNAddress:
    interface_patt = re.compile(r'(\w+):\s+flags=.*')
    ip_add_patt = re.compile(r'inet\s+(\S+)\s+netmask.*')

    @classmethod
    def find_match(cls, regex_patt, line):
        """Return a match either interface or ip address"""
        if regex_patt.search(line):
            match = regex_patt.search(line)
            return match[1]
        else:
            return False

    @classmethod
    def extract_ifconfig_output(cls):
        """Return a list with ifconfig output from BMN"""
        ifconfig_stream = popen('ifconfig')
        return ifconfig_stream.readlines()


class ExtractInterfaces:

    @classmethod
    def bmn_network_info(cls):
        """ Parse the ifconfig output and extract interface id
            and ip address, save the results in a dictionary
        """
        interfaces = dict()
        ifconfig = BMNAddress.extract_ifconfig_output()
        for line in ifconfig:
            if BMNAddress.find_match(
                    BMNAddress.interface_patt, line):
                intf_id = BMNAddress.find_match(
                    BMNAddress.interface_patt, line)
                interfaces[intf_id] = ""
            if BMNAddress.find_match(BMNAddress.ip_add_patt, line):
                ip_add = BMNAddress.find_match(
                    BMNAddress.ip_add_patt, line)
                interfaces[intf_id] = ip_add
        CredsMenu.important_info['bmn_ip'] = interfaces['tun2']


class CredsMenu:
    important_info = dict()

    @staticmethod
    def ask_os_info():
        system('clear')
        print("\n==========================================================")
        print("I need some more information from you.\n"
              "It's important that you are accurate at entering this info\n"
              "as it will be critical for the successful OS upload.")
        print("==========================================================\n")
        message = "Enter OS filename to upload: "
        CredsMenu.important_info['image_name'] = ScriptMenu.ask_user(message)
        message = "Enter MD5 hash of Image to stage: "
        CredsMenu.important_info['md5_hash'] = ScriptMenu.ask_user(message)

    @staticmethod
    def rancid_creds_info():
        system('clear')
        print("\n===========================================================")
        print("Please provide the rancid credentials to login\n"
              "to network devices. If these credentials are incorrect\n"
              "Ansible won't be able to login and start the staging process.")
        print("===========================================================\n")
        message = "Enter RANCID username: "
        CredsMenu.important_info['rancid_user'] = ScriptMenu.ask_user(message)
        message = "Enter RANCID password: "
        CredsMenu.important_info['rancid_pass'] = ScriptMenu.ask_user(
            message, True)

    @staticmethod
    def ftp_password():
        system('clear')
        print("\n=====================================================")
        print("Enter the insecureftp password, this information\n"
              "is found in CDW's CyberVault and it's vital that\n"
              "you provide valid credentials to access insecure FTP.\n")
        print("=====================================================\n")
        message = "Enter InsecureFTP password: "
        CredsMenu.important_info['ftp_pass'] = ScriptMenu.ask_user(
            message, True)


class FTPupload():

    @staticmethod
    def get_info():
        CredsMenu.important_info['path'] = '/home/insecureftp/'
        CredsMenu.ask_os_info()
        CredsMenu.rancid_creds_info()
        CredsMenu.ftp_password()

    @staticmethod
    def update_os_images_file():
        ModifyYAML.open_os_images()


class SCPupload():

    @staticmethod
    def get_info():
        CredsMenu.important_info['path'] = path.expanduser('~')
        CredsMenu.ask_os_info()
        CredsMenu.rancid_creds_info()

    @staticmethod
    def update_os_images_file():
        ModifyYAML.open_os_images()


class ModifyYAML:
    file_content = dict()

    @staticmethod
    def open_os_images_file():
        with open('vars/os_images.yml') as os_file:
            ModifyYAML.file_content = yaml.safe_load(os_file)
        ModifyYAML.file_content['images']['os'] = CredsMenu.important_info['image_name']
        ModifyYAML.file_content['images']['os_md5'] = CredsMenu.important_info['md5_hash']
        ModifyYAML.file_content['images_path'] = CredsMenu.important_info['path']
        ModifyYAML.file_content['insecureftp_ip'] = CredsMenu.important_info['bmn_ip']

    @staticmethod
    def open_group_file():
        with open('group_vars/all.yml') as os_file:
            ModifyYAML.file_content = yaml.safe_load(os_file)
        ModifyYAML.file_content['ansible_connection'] = 'network_cli'
        ModifyYAML.file_content['ansible_network_os'] = 'ios'

        ModifyYAML.file_content['ansible_user'] = \
            CredsMenu.important_info['rancid_user']

        ModifyYAML.file_content['ansible_password'] = \
            CredsMenu.important_info['rancid_pass']

        ModifyYAML.file_content['ansible_become'] = True
        ModifyYAML.file_content['ansible_become_method'] = 'enable'

        ModifyYAML.file_content['ansible_become_password'] = \
            CredsMenu.important_info['rancid_pass']

        ModifyYAML.file_content['ansible_command_timeout'] = 14400

        if CredsMenu.important_info.get('ftp_pass', None):
            ModifyYAML.file_content['ftp_user'] = 'insecureftp'

            ModifyYAML.file_content['ftp_pass'] = \
                CredsMenu.important_info['ftp_pass']

        ModifyYAML.file_content['ansible_python_interpreter'] = \
            '/opt/bmn/lib/python3_bmn_network_venv/bin/python3'

    @staticmethod
    def edit_yaml_file(filename):
        with open(filename, 'w') as os_file:
            yaml.dump(ModifyYAML.file_content, os_file,
                      default_flow_style=False, sort_keys=False)


def main():
    interfaces = ExtractInterfaces.bmn_network_info()
    ScriptMenu.menu()
    ModifyYAML.open_os_images_file()
    ModifyYAML.edit_yaml_file('vars/os_images.yml')
    ModifyYAML.open_group_file()
    ModifyYAML.edit_yaml_file('group_vars/all.yml')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        system("clear")
        print("\n===========")
        print("Good Bye!!!")
        print("===========\n")
