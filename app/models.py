from enum import Enum
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional


class RatingIconType(str, Enum):
    RATING_ICON_TYPE_UNSPECIFIED = "RATING_ICON_TYPE_UNSPECIFIED"
    STAR = "STAR"
    HEART = "HEART"
    THUMBS_UP = "THUMBS_UP"


class QuestionType(str, Enum):
    CHOICE_QUESTION = "CHOICE_QUESTION"
    TEXT_QUESTION = "TEXT_QUESTION"
    SCALE_QUESTION = "SCALE_QUESTION"
    DATE_QUESTION = "DATE_QUESTION"
    TIME_QUESTION = "TIME_QUESTION"
    FILE_UPLOAD_QUESTION = "FILE_UPLOAD_QUESTION"
    ROW_QUESTION = "ROW_QUESTION"
    RATING_QUESTION = "RATING_QUESTION"


class ChoiceType(str, Enum):
    CHOICE_TYPE_UNSPECIFIED = "CHOICE_TYPE_UNSPECIFIED"
    RADIO = "RADIO"
    CHECKBOX = "CHECKBOX"
    DROP_DOWN = "DROP_DOWN"


class FileType(str, Enum):
    FILE_TYPE_UNSPECIFIED = "FILE_TYPE_UNSPECIFIED"
    ANY = "ANY"
    DOCUMENT = "DOCUMENT"
    PRESENTATION = "PRESENTATION"
    SPREADSHEET = "SPREADSHEET"
    DRAWING = "DRAWING"
    PDF = "PDF"
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"


# Ref: https://developers.google.com/forms/api/reference/rest/v1/forms#QuestionItem


class Action(str, Enum):
    GO_TO_ACTION_UNSPECIFIED = "GO_TO_ACTION_UNSPECIFIED"
    NEXT_SECTION = "NEXT_SECTION"
    RESTART_FORM = "RESTART_FORM"
    SUBMIT_FORM = "SUBMIT_FORM"


class ChoiceQuestionOption(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, extra="ignore")
    value: str
    isOther: bool = False
    # image: Optional[any] = None
    # goto_action: Optional[Action] = None
    # goto_section_id: Optional[str] = None


class ChoiceQuestion(BaseModel):
    type: ChoiceType
    options: List[ChoiceQuestionOption]
    shuffle: bool = False


class TextQuestion(BaseModel):
    paragraph: bool = False  # True for paragraph, False for short answer


class ScaleQuestion(BaseModel):
    low: int
    high: int
    low_label: Optional[str] = None
    high_label: Optional[str] = None


class DateQuestion(BaseModel):
    include_time: bool = Field(..., alias="includeTime")
    include_year: bool = Field(..., alias="includeYear")


class TimeQuestion(BaseModel):
    duration: bool


class FileUploadQuestion(BaseModel):
    folder_id: str = Field(..., alias="folderId")
    types: List[FileType]
    max_files: int = Field(..., alias="maxFiles")
    max_file_size: int = Field(..., alias="maxFileSize")


class RowQuestion(BaseModel):
    title: str


class RatingQuestion(BaseModel):
    rating_scale_level: int = Field(..., alias="ratingScaleLevel")
    icon_type: RatingIconType = Field(default=RatingIconType.STAR, alias="iconType")


class GoogleFormsItem(BaseModel):
    title: str
    description: str
    questionItem: Optional[dict] = None
    questionGroupItem: Optional[dict] = None
    pageBreakItem: Optional[dict] = None
    textItem: Optional[dict] = None
    imageItem: Optional[dict] = None
    videoItem: Optional[dict] = None

    def to_json(self):
        data = self.model_dump()
        return {k: v for k, v in data.items() if v is not None}



class SimpleQuestion(BaseModel):
    """Represents a simplified question configuration for a Google Form."""

    model_config = ConfigDict(arbitrary_types_allowed=True, extra="ignore")

    title: str
    type: QuestionType
    required: bool
    multiple_choice: Optional[bool]
    long_answer: Optional[bool]
    choices: Optional[List[str]]
    description: Optional[str]

    def to_google_question_item(self, upload_folder_id: Optional[str] = None):
        form_question = {
            "required": self.required,
        }
        if self.type == QuestionType.CHOICE_QUESTION:
            form_question["choiceQuestion"] = ChoiceQuestion(
                type=ChoiceType.DROP_DOWN if self.multiple_choice else ChoiceType.RADIO,
                options=[ChoiceQuestionOption(**opt) for opt in [{"value": c} for c in self.choices]],
            ).model_dump()

        elif self.type == QuestionType.TEXT_QUESTION:
            form_question["textQuestion"] = TextQuestion(paragraph=self.long_answer or False).model_dump()

        elif self.type == QuestionType.SCALE_QUESTION:
            form_question["scaleQuestion"] = ScaleQuestion(low=1, high=5).model_dump()

        elif self.type == QuestionType.DATE_QUESTION:
            form_question["dateQuestion"] = DateQuestion.model_construct(include_time=False, include_year=False).model_dump()

        elif self.type == QuestionType.TIME_QUESTION:
            form_question["timeQuestion"] = TimeQuestion(duration=False).model_dump()

        elif self.type == QuestionType.FILE_UPLOAD_QUESTION:
            if not upload_folder_id:
                # This indicates a logic error if we reach here without an ID for a file upload question
                from loguru import logger
                logger.error("FileUploadQuestion requires an upload_folder_id, but none was provided.")
                # For now, let's create it with an empty folderId, which Google Forms API might reject or handle with a default.
                effective_folder_id = ""
            else:
                effective_folder_id = upload_folder_id
            
            form_question["fileUploadQuestion"] = FileUploadQuestion(
                folderId=effective_folder_id, 
                types=[FileType.ANY], 
                maxFiles=1, 
                maxFileSize=10485760  # 10MB in bytes
            ).model_dump()

        elif self.type == QuestionType.ROW_QUESTION:
            form_question["rowQuestion"] = RowQuestion(title=self.title).model_dump()

        elif self.type == QuestionType.RATING_QUESTION:
            form_question["ratingQuestion"] = RatingQuestion(
                ratingScaleLevel=5, iconType=RatingIconType.STAR
            ).model_dump(by_alias=True)

        else:
            raise ValueError(f"Unsupported question type: {self.type}")
        return {"question": form_question}


class SimpleForm(BaseModel):
    """Represents a Simplified Google Form object"""

    model_config = ConfigDict(arbitrary_types_allowed=True, extra="ignore")

    title: str
    fields: List[SimpleQuestion]
    is_quiz: Optional[bool]
    description: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            title=data["title"],
            fields=[SimpleQuestion(**q) for q in data["fields"]],
            description=data.get("description"),
            is_quiz=data.get("is_quiz", False),
        )

    def to_google_form(self, form_id: str, upload_folder_id: Optional[str] = None) -> dict:
        """Converts the simplified form data to the Google Forms API format."""
        items = []
        for field in self.fields:
            if field.type == QuestionType.FILE_UPLOAD_QUESTION:
                from loguru import logger
                # https://developers.google.com/workspace/forms/api/reference/rest/v1/forms#FileUploadQuestion
                logger.info(f"Skipping file upload question '{field.title}' as per current Google Forms API limitations.")
                continue

            question_item_payload = field.to_google_question_item(upload_folder_id=upload_folder_id)
            items.append(
                GoogleFormsItem(
                    title=field.title,
                    description=field.description or "",
                    questionItem=question_item_payload,
                ).to_json()
            )

        return {
            "formId": form_id,
            "info": {
                "title": self.title,
                "description": self.description or self.title,
                "documentTitle": self.title,
            },
            "items": items,
            "settings": {"quizSettings": {"isQuiz": self.is_quiz or False}},
        }
