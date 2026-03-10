import pickle
import re
from collections import UserDict
from datetime import datetime, timedelta

from rich.console import Console
from rich.table import Table
from rich import box

from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit import PromptSession


console = Console()


# =========================
# Phone normalization
# =========================
def uniform_number(phone_number: str) -> str | None:
    phone_number = phone_number.strip()
    phone_number = re.sub(r"[^0-9+]", "", phone_number)

    if phone_number.startswith("+380"):
        normalized = phone_number
    elif phone_number.startswith("380"):
        normalized = "+" + phone_number
    elif phone_number.startswith("0"):
        normalized = "+38" + phone_number
    else:
        return None

    if re.fullmatch(r"\+380\d{9}", normalized):
        return normalized
    return None


# =========================
# Fields
# =========================
class Field:
    def __init__(self, value):
        self.value = value

    def __str__(self):
        return str(self.value)


class Name(Field):
    pass


class Phone(Field):
    def __init__(self, value: str):
        normalized = uniform_number(value)

        if not normalized:
            raise ValueError("Invalid Ukrainian phone number")

        super().__init__(normalized)


class Birthday(Field):
    def __init__(self, value: str):
        try:
            date_value = datetime.strptime(value, "%d.%m.%Y")
        except ValueError:
            raise ValueError("Use format DD.MM.YYYY")

        super().__init__(date_value)


class Email(Field):
    def __init__(self, value: str):
        pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"

        if not re.match(pattern, value):
            raise ValueError("Invalid email")

        super().__init__(value)


class Address(Field):
    pass


# =========================
# Record
# =========================
class Record:

    def __init__(self, name: str):
        self.name = Name(name)
        self.phones = []
        self.birthday = None
        self.email = None
        self.address = None

    def add_phone(self, phone):
        self.phones.append(Phone(phone))

    def remove_phone(self, phone):

        for p in self.phones:
            if p.value == phone:
                self.phones.remove(p)
                return True

        return False

    def replace_phone(self, old_phone, new_phone):

        for i, p in enumerate(self.phones):
            if p.value == old_phone:
                self.phones[i] = Phone(new_phone)
                return True

        return False

    def add_birthday(self, birthday):
        self.birthday = Birthday(birthday)

    def add_email(self, email):
        self.email = Email(email)

    def add_address(self, address):
        self.address = Address(address)


# =========================
# AddressBook
# =========================
class AddressBook(UserDict):

    def add_record(self, record):
        self.data[record.name.value] = record

    def find(self, name):
        return self.data.get(name)

    def delete(self, name):

        if name in self.data:
            del self.data[name]
            return True

        return False


# =========================
# Command autocomplete
# =========================
class CommandCompleter(Completer):

    def __init__(self, commands):
        self.commands = commands

    def get_completions(self, document, complete_event):

        word = document.get_word_before_cursor().lower()

        for command in self.commands:
            if command.startswith(word):
                yield Completion(command, start_position=-len(word))


# =========================
# Helper functions
# =========================
def ask_yes_no(text):

    while True:

        answer = input(text + " (y/n): ").lower()

        if answer in ["y", "n"]:
            return answer == "y"

        print("Please type y or n")


# =========================
# Birthday helpers
# =========================
def next_birthday(birthday_date: datetime) -> datetime:
    today = datetime.today()
    year = today.year

    try:
        next_bd = birthday_date.replace(year=year)
    except ValueError:
        # Обробка 29 лютого у невисокосному році
        next_bd = birthday_date.replace(year=year, day=28)

    if next_bd < today:
        try:
            next_bd = birthday_date.replace(year=year + 1)
        except ValueError:
            next_bd = birthday_date.replace(year=year + 1, day=28)

    return next_bd


def days_until_birthday(birthday_date: datetime) -> int:
    next_bd = next_birthday(birthday_date)
    delta = next_bd - datetime.today()
    return delta.days


# =========================
# Contacts logic
# =========================
def create_contact(book):

    name = input("Enter name: ")

    if book.find(name):
        print("Contact already exists")
        return

    record = Record(name)

    while ask_yes_no("Add phone"):

        try:
            phone = input("Phone: ")
            record.add_phone(phone)
        except ValueError as e:
            print(e)

    if ask_yes_no("Add birthday"):

        try:
            record.add_birthday(input("Birthday DD.MM.YYYY: "))
        except ValueError as e:
            print(e)

    if ask_yes_no("Add email"):

        try:
            record.add_email(input("Email: "))
        except ValueError as e:
            print(e)

    if ask_yes_no("Add address"):
        record.add_address(input("Address: "))

    book.add_record(record)

    print("Contact created")


def edit_contact(book):

    name = input("Contact name: ")

    record = book.find(name)

    if not record:
        print("Contact not found")
        return

    if ask_yes_no("Edit phones"):

        print("Phones:", ", ".join(p.value for p in record.phones))

        print("1 add")
        print("2 remove")
        print("3 replace")

        option = input("Option: ")

        if option == "1":

            try:
                record.add_phone(input("New phone: "))
            except ValueError as e:
                print(e)

        elif option == "2":

            phone = input("Phone to remove: ")

            if not record.remove_phone(phone):
                print("Phone not found")

        elif option == "3":

            old = input("Old phone: ")
            new = input("New phone: ")

            try:
                record.replace_phone(old, new)
            except ValueError as e:
                print(e)

    if ask_yes_no("Edit birthday"):

        try:
            record.add_birthday(input("Birthday: "))
        except ValueError as e:
            print(e)

    if ask_yes_no("Edit email"):

        try:
            record.add_email(input("Email: "))
        except ValueError as e:
            print(e)

    if ask_yes_no("Edit address"):
        record.add_address(input("Address: "))

    print("Contact updated")


def delete_contact(book):

    name = input("Contact name: ")

    if book.delete(name):
        print("Deleted")
    else:
        print("Contact not found")


# =========================
# Display
# =========================
def show_contacts(book):

    if not book.data:
        print("No contacts")
        return

    table = Table(title="Contacts", box=box.ROUNDED)

    table.add_column("Name")
    table.add_column("Phones")
    table.add_column("Birthday")
    table.add_column("Email")
    table.add_column("Address")

    for record in book.data.values():

        phones = ", ".join(p.value for p in record.phones)
        birthday = record.birthday.value.strftime(
            "%d.%m.%Y") if record.birthday else ""
        email = record.email.value if record.email else ""
        address = record.address.value if record.address else ""

        table.add_row(record.name.value, phones, birthday, email, address)

    console.print(table)


def show_help():

    table = Table(title="Commands", box=box.ROUNDED)

    table.add_column("Command")
    table.add_column("Description")

    table.add_row("add", "Create contact")
    table.add_row("edit", "Edit contact")
    table.add_row("delete", "Delete contact")
    table.add_row("all", "Show contacts")
    table.add_row("hello", "Greeting")
    table.add_row("help", "Show commands")
    table.add_row("exit", "Exit program")
    table.add_row("birthdays", "Show upcoming birthdays")
    table.add_row("show-birthday NAME", "Show birthday of specific contact")

    console.print(table)


def show_upcoming_birthdays(book, days_range=30):
    if not book.data:
        print("No contacts")
        return

    table = Table(
        title=f"Upcoming Birthdays (next {days_range} days)", box=box.ROUNDED)
    table.add_column("Name")
    table.add_column("Birthday")
    table.add_column("In days")

    today = datetime.today()
    found = False

    for record in book.data.values():
        if record.birthday:
            days_left = days_until_birthday(record.birthday.value)
            if days_left <= days_range:
                found = True
                table.add_row(
                    record.name.value,
                    record.birthday.value.strftime("%d.%m.%Y"),
                    str(days_left)
                )

    if found:
        console.print(table)
    else:
        print(f"No birthdays in the next {days_range} days")


def show_birthday(book, name):
    record = book.find(name)

    if not record:
        print("Contact not found")
        return

    if not record.birthday:
        print(f"{name} has no birthday set")
        return

    days_left = days_until_birthday(record.birthday.value)
    bd_str = record.birthday.value.strftime("%d.%m.%Y")
    print(f"{name}'s birthday: {bd_str} (in {days_left} days)")


# =========================
# Save / Load
# =========================
def save_data(book):

    with open("addressbook.pkl", "wb") as f:
        pickle.dump(book, f)


def load_data():

    try:
        with open("addressbook.pkl", "rb") as f:
            return pickle.load(f)
    except FileNotFoundError:
        return AddressBook()


# =========================
# Main
# =========================
def main():

    book = load_data()

    commands = ["add", "edit", "delete", "all", "hello",
                "help", "exit", "birthdays", "show-birthday"]

    session = PromptSession()
    completer = CommandCompleter(commands)

    console.print(
        "[green]Assistant bot started, type [bold]help[/bold] for available commands[/green]\n")

    while True:

        user_input = session.prompt(
            "Type command: ", completer=completer).strip()

        cmd_lower = user_input.lower()

        if cmd_lower == "exit":

            save_data(book)
            break

        elif cmd_lower == "hello":
            print("How can I help you?")

        elif cmd_lower == "help":
            show_help()

        elif cmd_lower == "add":
            create_contact(book)

        elif cmd_lower == "edit":
            edit_contact(book)

        elif cmd_lower == "delete":
            delete_contact(book)

        elif cmd_lower == "all":
            show_contacts(book)

        elif cmd_lower == "birthdays":
            show_upcoming_birthdays(book)

        elif cmd_lower.startswith("show-birthday"):
            parts = user_input.split(maxsplit=1)
            if len(parts) == 2:
                show_birthday(book, parts[1])
            else:
                print("Usage: show-birthday NAME")

        else:
            print("Unknown command")


if __name__ == "__main__":
    main()
