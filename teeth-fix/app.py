import os
from dotenv import load_dotenv
import streamlit as st
import requests
from io import BytesIO

# Load variables from .env
load_dotenv()

BACKEND_URL = os.getenv("BACKEND_URL")

st.set_page_config(page_title="Teeth Fix AI", page_icon="🦷")
st.title("🦷 Teeth Fix AI")
st.markdown("Transform your smile using the **Nano Banana** engine.")

# User Information Fields
with st.sidebar:
    st.header("User Details")
    name = st.text_input("Name")
    email = st.text_input("Email")
    phone = st.text_input("Phone (with +)")

# Image Upload
image_file = st.file_uploader("Upload Image", type=["png", "jpg", "jpeg"])

if st.button("Generate Perfect Smile"):
    if not image_file:
        st.error("Please upload an image first.")
    else:
        with st.spinner("AI is working on your smile..."):
            try:
                # Prepare the file for the POST request
                files = {"image": (image_file.name, image_file.getvalue(), image_file.type)}
                
                # Send request to FastAPI
                response = requests.post(BACKEND_URL, files=files)

                if response.status_code == 200:
                    # Check the content type to decide how to display results
                    content_type = response.headers.get("Content-Type")

                    if "image" in content_type:
                        # Success: Display the edited image
                        st.subheader("Results")
                        cols = st.columns(2)
                        cols[0].image(image_file, caption="Original Image")
                        cols[1].image(response.content, caption="Fixed by Nano Banana")
                        
                        # Download button for the new image
                        st.download_button(
                            label="Download Fixed Image",
                            data=response.content,
                            file_name="fixed_teeth.png",
                            mime="image/png"
                        )
                    else:
                        # Handled Error/Text: Display the AI message
                        data = response.json()
                        st.warning(f"AI Message: {data.get('message')}")
                else:
                    st.error(f"Server Error: {response.status_code}")
                    st.info(response.text)

            except Exception as e:
                st.error(f"Connection Error: {str(e)}")