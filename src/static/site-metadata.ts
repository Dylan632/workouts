interface ISiteMetadataResult {
  siteTitle: string;
  siteUrl: string;
  description: string;
  keywords: string;
  logo: string;
  navLinks: {
    name: string;
    url: string;
  }[];
}

const getBasePath = () => {
  const baseUrl = import.meta.env.BASE_URL;
  return baseUrl === '/' ? '' : baseUrl;
};

const data: ISiteMetadataResult = {
  siteTitle: 'Dylan Workouts',
  siteUrl: 'https://dylan632.github.io/workouts/',
  logo: 'https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQTtc69JxHNcmN1ETpMUX4dozAgAN6iPjWalQ&usqp=CAU',
  description: 'Dylan personal workout dashboard',
  keywords: 'workouts, running, cycling, riding, hiking, swimming',
  navLinks: [
    {
      name: 'Running',
      url: 'https://dylan632.github.io/running_page/',
    },
    {
      name: 'Cycling',
      url: 'https://dylan632.github.io/cycling/',
    },
    {
      name: 'Summary',
      url: `${getBasePath()}/summary`,
    },
  ],
};

export default data;
