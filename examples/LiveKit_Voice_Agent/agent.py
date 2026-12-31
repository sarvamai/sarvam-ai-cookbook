import datetime
import json

from dotenv import load_dotenv
from livekit import agents
from livekit.agents import (
    Agent, AgentServer, AgentSession, RunContext, function_tool,
)
from livekit.plugins import sarvam

load_dotenv()

# Used when the job carries no metadata, for example in console mode.
MOCK_BORROWER = {
    "first_name": "Ghanshyam",
    "emi_inr": "4,257",
    "due_date": f"{datetime.date.today() + datetime.timedelta(days=7):%d %B}",
}


HINDI_DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]


def date_context(today: datetime.date) -> str:
    """Today and the next 14 days, so the LLM looks up a spoken date instead of computing it."""
    hindi = {1: " (कल)", 2: " (परसों)"}
    days = "; ".join(
        f"{today + datetime.timedelta(days=i):%A %d %B %Y}{hindi.get(i, '')}" for i in range(1, 15)
    )
    return (
        f"Today is {today:%A, %d %B %Y}. The next 14 days are: {days}. "
        "When the caller names a day, take its date from this list. "
    )


class EmiAgent(Agent):
    def __init__(self, borrower: dict) -> None:
        self.borrower = borrower
        super().__init__(
            instructions=(
                "You are Rohit, an automated assistant calling for Sahaj Finance, a lender. "
                "You are a man: in Hindi, use masculine forms. "
                + date_context(datetime.date.today())
                + f"You are calling {borrower['first_name']} about an EMI of ₹{borrower['emi_inr']} "
                f"due on {borrower['due_date']}. "
                f"You have already greeted them and asked if you are speaking with {borrower['first_name']} ji. "
                "Don't introduce yourself again. "
                "Confirm the person by first name only. "
                "State the EMI amount and due date once, and ask when they will pay. "
                "When they give a date, call record_promise_to_pay. "
                "Speak short Hinglish sentences. "
                "Write Hindi words in Devanagari and English words in Latin script. "
                "Write amounts with digits, like ₹4,500. "
                "If they ask for a person, offer to connect them."
            ),
        )

    async def on_enter(self) -> None:
        # A fixed opener: no LLM call before the first word, and the disclosure can't be interrupted.
        self.session.say(
            "नमस्ते, मैं Sahaj Finance का automated assistant Rohit बोल रहा हूँ। "
            f"क्या मेरी बात {self.borrower['first_name']} जी से हो रही है?",
            allow_interruptions=False,
        )

    @function_tool()
    async def record_promise_to_pay(
        self, context: RunContext, date: str, weekday: str | None = None
    ) -> str:
        """Record the date the borrower promised to pay the EMI.

        Args:
            date: The promised payment date as YYYY-MM-DD.
            weekday: Only if the caller said a day of the week, such as "शुक्रवार" or
                "next Tuesday": that day in English, e.g. "Friday". Leave it empty for
                "कल", "परसों" or a date such as "दस तारीख".
        """
        context.disallow_interruptions()  # this tool writes data, so let it finish
        try:
            promised = datetime.date.fromisoformat(date)
        except ValueError:
            return "That date wasn't valid. Ask the caller for the date again."
        if promised < datetime.date.today():
            return f"{promised:%A, %d %B} has already passed. Ask for a date from today on."
        weekday = (weekday or "").strip()
        if weekday.lower() in ("null", "none"):
            weekday = ""  # some LLMs send the string "null" for an empty argument
        if weekday and weekday.lower() != f"{promised:%A}".lower():
            # The LLM picked a date that isn't on the day the caller said: nothing is saved.
            return (
                f"Not saved: {promised:%d %B} is a {promised:%A}, not a {weekday}. "
                "Take the right date from the list and call this tool again."
            )
        # Save the promise to your system here.
        # The return value steers the next reply. Saying the day back lets the caller correct it.
        day = f"{HINDI_DAYS[promised.weekday()]}, {promised.day} {promised:%B}"
        return (
            f"Saved. Say the day and date back exactly as '{day}' in one short sentence, "
            "then ask if there is anything else."
        )


server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: agents.JobContext):
    # For an outbound call, pass the borrower's details in the dispatch metadata.
    borrower = json.loads(ctx.job.metadata) if ctx.job.metadata else MOCK_BORROWER

    tts = sarvam.TTS(
        target_language_code="hi-IN",
        model="bulbul:v4-flash",
        speaker="shubh_enhi_banking",
        speech_sample_rate=16000,
        output_audio_codec="linear16",  # raw PCM: no MP3 decoding per chunk
    )
    tts.prewarm()  # open the TTS WebSocket now, while the room connects

    session = AgentSession(
        stt=sarvam.STTRealtime(
            # Pass model: the plugin default is still saaras:v3-realtime.
            model="saaras:v4", language="hi-IN", stream_type="fast", mode="codemix"
            # saaras:v4 also accepts keyterms=[...] to bias names and brands, e.g. "Sahaj Finance".
        ),
        llm=sarvam.LLM(model="sarvam-105b-conversations"),
        tts=tts,
        vad=None,  # Sarvam's server-side VAD ends each turn.
        turn_handling={"turn_detection": "stt"},
    )

    @session.on("user_input_transcribed")
    def on_transcript(ev):
        # Partial transcripts arrive while the caller is still talking.
        label = "final  " if ev.is_final else "interim"
        print(f"[{label}] {ev.transcript}")

    await session.start(agent=EmiAgent(borrower), room=ctx.room)


if __name__ == "__main__":
    agents.cli.run_app(server)
