
from django import forms
from django.utils import timezone
from PIL import Image as PILImage, UnidentifiedImageError

from .models import Item, Claim


class ItemForm(forms.ModelForm):
    item_name = forms.CharField(
    max_length=200,
    strip=True
)

    class Meta:
        model = Item

        fields = [
            'item_name',
            'item_type',
            'category',
            'description',
            'date',
            'location',
            'image',
        ]

        widgets = {
            'item_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter item name'
            }),

            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Describe your item',
                'rows': 4
            }),

            'date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control'
            }),

            'location': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter location'
            }),

            'image': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': '.jpg,.jpeg,.png,.webp'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Prevent selecting a future date
        today = timezone.localdate()
        self.fields['date'].widget.attrs['max'] = today.isoformat()

    def clean_date(self):
        selected_date = self.cleaned_data.get('date')

        if selected_date and selected_date > timezone.localdate():
            raise forms.ValidationError(
                "Future dates are not allowed. Please select today or a past date."
            )

        return selected_date

    def clean_image(self):
        uploaded_image = self.cleaned_data.get('image')

        # No new image selected, or existing image retained
        if not uploaded_image:
            return uploaded_image

        if getattr(uploaded_image, '_committed', False):
            return uploaded_image

        # Maximum image size: 2 MB
        max_size = 2 * 1024 * 1024

        if uploaded_image.size > max_size:
            raise forms.ValidationError(
                "Image size must not exceed 2 MB."
            )

        # Allowed file extensions
        allowed_extensions = ['.jpg', '.jpeg', '.png', '.webp']

        file_name = uploaded_image.name.lower()

        if not any(file_name.endswith(ext) for ext in allowed_extensions):
            raise forms.ValidationError(
                "Only JPG, JPEG, PNG and WEBP images are allowed."
            )

        # Verify actual image format using Pillow
        try:
            uploaded_image.seek(0)

            with PILImage.open(uploaded_image) as image:
                actual_format = image.format

                allowed_formats = ['JPEG', 'PNG', 'WEBP']

                if actual_format not in allowed_formats:
                    raise forms.ValidationError(
                        "Invalid image format. Please upload JPG, JPEG, PNG or WEBP."
                    )

        except UnidentifiedImageError:
            raise forms.ValidationError(
                "The uploaded file is not a valid image."
            )

        except OSError:
            raise forms.ValidationError(
                "Unable to read this image. Please upload another image."
            )

        finally:
            uploaded_image.seek(0)

        return uploaded_image


class ClaimForm(forms.ModelForm):

    class Meta:
        model = Claim

        fields = ['claim_message']

        widgets = {
            'claim_message': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Explain why this item belongs to you. Provide identifying details.',
                'rows': 5,
                'required': True
            })
        }
