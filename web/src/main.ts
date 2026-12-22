import { mount } from "svelte";
import Page from "./Page.svelte";
import { app } from "./app.svelte";
import "./style.css";

mount(Page, { target: document.body });

// For the browser console and scripted checks.
Object.assign(window, { palimpsest: app });
