from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Article, Tag, clean_tag

MAX_TAGS = 10


class ArticleForm(forms.ModelForm):
    tags_text = forms.CharField(label=_("Tags"), required=False, max_length=400,
                                help_text=_("Separated by commas, e.g. printer, network, LaserJet M404. Tickets that mention a tag suggest the article."),
                                widget=forms.TextInput(attrs={"autocomplete": "off"}))

    class Meta:
        model = Article
        fields = ("title", "body", "sources")
        widgets = {
            "sources": forms.Textarea(attrs={"rows": 3, "placeholder": _("e.g. HP support page — https://support.hp.com/…")}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and not self.is_bound:
            self.initial["tags_text"] = ", ".join(t.name for t in self.instance.tags.all())

    def clean_tags_text(self):
        names = {}
        for raw in self.cleaned_data["tags_text"].split(","):
            name = clean_tag(raw)
            if name:
                names.setdefault(name.casefold(), name)
        if len(names) > MAX_TAGS:
            raise forms.ValidationError(_("At most %(n)s tags.") % {"n": MAX_TAGS})
        return list(names.values())

    def save_tags(self, article):
        article.tags.set([Tag.get(n) for n in self.cleaned_data["tags_text"]])
