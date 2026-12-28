// Los idiomas de la web. El español vive en / y el inglés en /en/.
// Cada componente guarda sus propios textos y elige con translate():
//
//   const t = translate(Astro.currentLocale, {
//     es: { title: 'Aprendiendo' },
//     en: { title: 'Learning' },
//   });
//
// Si a un idioma le falta un texto, TypeScript avisa en el editor.
export type Locale = 'es' | 'en';

export function translate<Texts>(
	locale: string | undefined,
	texts: { es: Texts; en: NoInfer<Texts> },
): Texts {
	return locale === 'en' ? texts.en : texts.es;
}
