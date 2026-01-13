from decimal import Decimal
from num2words import num2words
import re

from entrypoints.api.serializers import (
    OpenAccountToolCallParameters,
    CloseAccountToolCallParameters,
    FreezeAccountToolCallParameters,
    UnfreezeAccountToolCallParameters,
)
from infrastructure.models import AccountStatus
from infrastructure.repositories import (
    create_account,
    close_account,
    update_account_status,
    get_account_by_title_and_user,
    get_accounts_by_user,
    generate_account_number,
    transfer_money_between_accounts,
)


async def open_account(
    user_id: str,
    tool_parameters: OpenAccountToolCallParameters,
) -> str:
    """Open a new bank account"""
    # Check if account with same title already exists
    existing_account = await get_account_by_title_and_user(
        tool_parameters.account_title, user_id
    )

    if existing_account:
        return (
            f"An account with the name '{tool_parameters.account_title}' already exists"
        )

    # Generate unique account number
    account_number = await generate_account_number()

    # Create the account
    account = await create_account(
        account_number=account_number,
        user_id=user_id,
        title=tool_parameters.account_title,
        initial_balance=Decimal("0.00"),
    )

    return f"Successfully opened account '{tool_parameters.account_title}' with account number {account_number}"


async def close_account_tool(
    call_id: int,
    user_id: str,
    tool_parameters: CloseAccountToolCallParameters,
) -> str:
    """Close a bank account"""
    # Find the account to close
    account = await get_account_by_title_and_user(
        tool_parameters.account_title, user_id
    )

    if not account:
        return f"Account '{tool_parameters.account_title}' not found"

    if account.status == AccountStatus.CLOSED:
        return f"Account '{tool_parameters.account_title}' is already closed"

    # Check if there's a balance that needs to be transferred
    transfer_to_account = None
    if account.balance > 0:
        if not tool_parameters.transfer_to_account_title:
            return f"Account has a balance of {account.balance}. Please specify an account to transfer the remaining funds to."

        transfer_to_account = await get_account_by_title_and_user(
            tool_parameters.transfer_to_account_title, user_id
        )

        if not transfer_to_account:
            return f"Transfer destination account '{tool_parameters.transfer_to_account_title}' not found"

        if transfer_to_account.status != AccountStatus.ACTIVE:
            return f"Transfer destination account '{tool_parameters.transfer_to_account_title}' is not active"

        if transfer_to_account.id == account.id:
            return "Cannot transfer funds to the same account being closed"

        # Transfer the remaining balance
        await transfer_money_between_accounts(
            account.id,
            transfer_to_account.id,
            account.balance,
            call_id=call_id,
        )

    # Close the account
    transfer_to_id = transfer_to_account.id if transfer_to_account else None
    closed_account = await close_account(account.id, transfer_to_id)

    if not closed_account:
        return "Failed to close the account"

    if transfer_to_account:
        return f"Successfully closed account '{tool_parameters.account_title}' and transferred {account.balance} to '{tool_parameters.transfer_to_account_title}'"
    else:
        return f"Successfully closed account '{tool_parameters.account_title}'"


async def freeze_account(
    call_id: int,
    user_id: str,
    tool_parameters: FreezeAccountToolCallParameters,
) -> str:
    """Freeze a bank account"""
    account = await get_account_by_title_and_user(
        tool_parameters.account_title, user_id
    )

    if not account:
        return f"Account '{tool_parameters.account_title}' not found"

    if account.status == AccountStatus.CLOSED:
        return f"Cannot freeze a closed account"

    if account.status == AccountStatus.SUSPENDED:
        return f"Account '{tool_parameters.account_title}' is already frozen"

    updated_account = await update_account_status(account.id, AccountStatus.SUSPENDED)

    if not updated_account:
        return "Failed to freeze the account"

    return f"Successfully froze account '{tool_parameters.account_title}'"


async def unfreeze_account(
    user_id: str,
    tool_parameters: UnfreezeAccountToolCallParameters,
) -> str:
    """Unfreeze a bank account"""
    account = await get_account_by_title_and_user(
        tool_parameters.account_title, user_id
    )

    if not account:
        return f"Account '{tool_parameters.account_title}' not found"

    if account.status == AccountStatus.CLOSED:
        return f"Cannot unfreeze a closed account"

    if account.status == AccountStatus.ACTIVE:
        return f"Account '{tool_parameters.account_title}' is not frozen"

    updated_account = await update_account_status(account.id, AccountStatus.ACTIVE)

    if not updated_account:
        return "Failed to unfreeze the account"

    return f"Successfully unfroze account '{tool_parameters.account_title}'"


# Languages supported by num2words library
NUM2WORDS_SUPPORTED_LANGUAGES = {
    "en", "ar", "cz", "de", "dk", "es", "fa", "fi", "fr", "he", "hu", "id",
    "it", "ja", "kn", "ko", "kz", "lt", "lv", "nl", "no", "pl", "pt", "ro",
    "ru", "sl", "sr", "sv", "te", "th", "tg", "tr", "uk", "vi", "zh",
    # Regional variants
    "en_GB", "en_IN", "en_NG", "es_CO", "es_GT", "es_NI", "es_VE",
    "fr_BE", "fr_CH", "fr_DZ", "pt_BR",
}


def numbers_to_words(text: str, lang: str = "en") -> str:
    """Convert numbers in text to words. Only applies for supported languages."""
    # Skip conversion for unsupported languages (e.g., Malay 'ms')
    if lang not in NUM2WORDS_SUPPORTED_LANGUAGES:
        return text

    def replace(match):
        number = match.group(0)
        # handle integers and decimals
        if "." in number:
            whole, frac = number.split(".")
            return f"{num2words(int(whole), lang=lang)} point {' '.join(num2words(int(d), lang=lang) for d in frac)}"
        return num2words(int(number), lang=lang)

    return re.sub(r"\b\d+(\.\d+)?\b", replace, text)


def ringgit_to_words(amount: float, lang: str = "en") -> str:
    """Convert ringgit amount to words. Only applies for supported languages."""
    ringgit = int(amount)
    sen = int(round((amount - ringgit) * 100))

    # Skip conversion for unsupported languages
    if lang not in NUM2WORDS_SUPPORTED_LANGUAGES:
        if sen:
            return f"{ringgit} ringgit and {sen} sen"
        return f"{ringgit} ringgit"

    if sen:
        return f"{num2words(ringgit, lang=lang)} ringgit and {num2words(sen, lang=lang)} sen"
    return f"{num2words(ringgit, lang=lang)} ringgit"


async def list_accounts(user_id: str, lang: str = "en") -> str:
    """List all accounts for a user with amounts converted to words."""
    accounts = await get_accounts_by_user(user_id)

    if not accounts:
        return "You don't have any bank accounts yet. Would you like to open one?"

    account_list = []
    for account in accounts:
        status_text = account.status.value
        balance_text = ringgit_to_words(account.balance, lang=lang)
        account_number_text = numbers_to_words(str(account.account_number), lang=lang)

        account_list.append(
            f"- {account.title}: Account number {account_number_text}, "
            f"Balance: {balance_text}, Status: {status_text}"
        )

    # Convert account count to words only for supported languages
    if lang in NUM2WORDS_SUPPORTED_LANGUAGES:
        count_text = num2words(len(accounts), lang=lang)
    else:
        count_text = str(len(accounts))

    header = f"You have {count_text} accounts:\n"
    return header + "\n".join(account_list)